---
name: kubernetes-operations
description: Kubernetes operations including manifests, Helm charts, operators, troubleshooting, and resource management
---

# Kubernetes Operations

## Deployment Manifest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-server
  labels:
    app: api-server
    version: v1
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: api-server
  template:
    metadata:
      labels:
        app: api-server
        version: v1
    spec:
      containers:
        - name: api
          image: registry.example.com/api:1.2.0
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          livenessProbe:
            httpGet: { path: /healthz, port: 8080 }
            initialDelaySeconds: 10
            periodSeconds: 15
          readinessProbe:
            httpGet: { path: /ready, port: 8080 }
            initialDelaySeconds: 5
            periodSeconds: 5
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef: { name: db-credentials, key: url }
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels: { app: api-server }
```

`requests` drive scheduling (the scheduler only places a pod on a node with enough unclaimed capacity) and `limits` drive the kubelet's enforcement (CPU gets throttled at the limit; memory over the limit gets the container OOM-killed). Omitting either turns a workload into a "noisy neighbor" that the scheduler can't reason about or that can starve co-located pods. `topologySpreadConstraints` with `maxSkew: 1` and `whenUnsatisfiable: DoNotSchedule` caps the difference in pod count between any two nodes at 1 and refuses to schedule rather than pile pods onto one node — this bounds the blast radius of a single node failure to at most `ceil(replicas / nodeCount)` pods, which is the whole point of spreading a replicated workload.

Liveness vs. readiness is a common source of self-inflicted outages: liveness failing restarts the container (use it only for "this process is truly wedged and a restart is the fix"); readiness failing just pulls the pod out of the Service's endpoint list without killing it (use it for "temporarily can't serve traffic," e.g. warming a cache or a dependency being down). Wiring a dependency check into liveness instead of readiness turns a transient downstream outage into a restart storm across every replica.

## Deployment Strategies: Rolling vs. Blue-Green vs. Canary

`RollingUpdate` (above) is the Deployment controller's built-in strategy: it incrementally swaps old pods for new ones, bounded by `maxSurge` (how many extra pods above `replicas` it may create) and `maxUnavailable` (how many may be down at once). `maxUnavailable: 0` guarantees capacity never drops below `replicas`, at the cost of a slower rollout (it can only add, never remove, until new pods pass readiness) and a window where old and new versions serve traffic side by side — your API must tolerate that mixed-version period (backward-compatible schema/contract changes).

- **Rolling update** — no extra infrastructure, built into the Deployment object, smallest resource overhead (`maxSurge` extra pods). Risk: a bad rollout is discovered gradually as it reaches more replicas; rollback is another rolling update, not instant.
- **Blue-green** — run two full environments, cut traffic over atomically (swap a Service selector or load-balancer target). Rollback is instant (flip back), but it costs 2x steady-state resources during the switch and doesn't catch bugs that only manifest under partial/mixed traffic.
- **Canary** — route a small traffic percentage to the new version (via two Deployments behind a weighted Service/Ingress, or a tool like Argo Rollouts/Flagger) and promote based on live error-rate/latency metrics. Smallest blast radius if the new version is bad — only the canary slice of users is affected — at the cost of operational complexity (needs metrics-driven promotion, not just a health check) and the same mixed-version tolerance requirement as rolling updates.

There's no universally-correct choice: rolling trades rollout speed for simplicity, blue-green trades resource cost for instant rollback, canary trades operational complexity for the smallest blast radius on a bad release.

## HorizontalPodAutoscaler

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-server
spec:
  scaleTargetRef: { apiVersion: apps/v1, kind: Deployment, name: api-server }
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource: { name: cpu, target: { type: Utilization, averageUtilization: 70 } }
    - type: Resource
      resource: { name: memory, target: { type: Utilization, averageUtilization: 80 } }
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

The HPA controller polls metrics every 15s (default) and computes, per metric, `desiredReplicas = ceil(currentReplicas × currentValue / targetValue)`. With multiple metrics defined, as here, it computes a desired count for *each* independently and **scales to the largest one** — the deployment scales to satisfy whichever resource is most constrained (if CPU wants 4 replicas and memory wants 6, it scales to 6). A ±10% tolerance band around the target avoids thrashing on noise. `stabilizationWindowSeconds: 300` on scale-down makes the controller look back over the last 5 minutes and pick the *highest* recommended replica count in that window before scaling down — this is what stops a brief dip in load from immediately shedding capacity that's needed again a minute later (scale-up has no such default delay, since reacting fast to load spikes is the point).

## Operators and Custom Resources

An Operator is a controller that watches a Custom Resource Definition (CRD) and drives real-world state toward whatever the CR declares — the same reconciliation model the built-in Deployment/ReplicaSet controllers use, extended to domain-specific resources (a `PostgresCluster` CRD that provisions a database cluster, a `Certificate` CRD that requests and renews TLS certs).

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: postgresclusters.db.example.com
spec:
  group: db.example.com
  names: { kind: PostgresCluster, plural: postgresclusters }
  scope: Namespaced
  versions:
    - name: v1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                replicas: { type: integer }
                version: { type: string }
```

```
reconcile(request):
  desired = get CR spec for request.name
  actual  = get live cluster state (StatefulSet, Service, Secret, ...)
  if actual doesn't match desired:
    apply the diff (create/update child objects)
  requeue with backoff on error, or after resyncPeriod otherwise
```

Two properties matter here, both borrowed from the same control-loop theory as thermostats: reconciliation is **level-triggered, not edge-triggered** — the loop compares current-vs-desired state and converges, rather than reacting to a specific "replicas changed from 3 to 5" event. This makes it self-healing: if something *else* mutates the child StatefulSet, the next reconcile (on resync or the next watch event) puts it back, because the loop only cares about desired-vs-actual, not what changed it. It's also why handlers must be idempotent — the same reconcile can run multiple times for one underlying change (at-least-once delivery of watch events) and must produce the same end state each time.

Because a cluster typically runs multiple replicas of a controller for HA, only one may reconcile at a time or they'd race on the same object — controller-runtime implements this with **leader election** over a Lease object (or ConfigMap/Endpoints in older versions): each replica tries to acquire/renew the lease; the holder reconciles, the rest sit idle as hot standbys and take over automatically if the leader's lease expires without renewal.

## Helm Chart Structure

```
chart/
  Chart.yaml
  values.yaml
  values-staging.yaml
  values-production.yaml
  templates/
    deployment.yaml
    service.yaml
    ingress.yaml
    hpa.yaml
    _helpers.tpl
```

```yaml
# values.yaml
replicaCount: 2
image: { repository: registry.example.com/api, tag: "1.2.0", pullPolicy: IfNotPresent }
resources:
  requests: { cpu: 100m, memory: 128Mi }
  limits: { cpu: 500m, memory: 512Mi }
autoscaling: { enabled: true, minReplicas: 2, maxReplicas: 10, targetCPUUtilization: 70 }
```

`helm template -f values-production.yaml chart/ | kubectl diff -f -` renders and previews a change before it touches the cluster — cheaper than finding out via a failed apply.

## Troubleshooting Commands

```bash
# Pod diagnostics
kubectl describe pod <pod> -n <ns>
kubectl logs <pod> -c <container> --previous     # logs from the crashed instance, not the restarted one
kubectl exec -it <pod> -- /bin/sh

# Resource usage
kubectl top pods -n <ns> --sort-by=memory
kubectl top nodes

# Network debugging from inside the cluster network
kubectl run debug --image=nicolaka/netshoot --rm -it -- bash
nslookup <service>.<ns>.svc.cluster.local

# Events sorted chronologically
kubectl get events -n <ns> --sort-by='.lastTimestamp'

# Pods stuck Pending or Failed (Evicted pods land in Failed, so this catches them too)
kubectl get pods -A --field-selector=status.phase!=Running,status.phase!=Succeeded

# CrashLoopBackOff/ImagePullBackOff do NOT show up in the query above: a restarting
# container still counts as phase=Running (the API's status.phase has no such state —
# CrashLoopBackOff is a container waiting-reason that kubectl's STATUS column decodes
# for display). Grep that rendered column instead:
kubectl get pods -A | grep -vE 'Running|Completed'
```

## Anti-Patterns

- Running as root without `securityContext.runAsNonRoot: true`
- Missing resource requests/limits — breaks scheduler bin-packing and lets one pod starve others
- `latest` (or no) image tag instead of a pinned, immutable version
- No `PodDisruptionBudget`, so a node drain or cluster-autoscaler scale-down can evict every replica at once
- Wiring a downstream dependency check into `livenessProbe` instead of `readinessProbe`
- No pod anti-affinity/topology spread on a replicated Deployment, letting a scheduler coincidentally stack all replicas on one node

## Checklist

- [ ] Every container has resource requests and limits
- [ ] Liveness and readiness probes configured with distinct semantics
- [ ] Images pinned to specific versions, not `latest`
- [ ] Secrets in Kubernetes Secrets or an external vault, not ConfigMaps
- [ ] `PodDisruptionBudget` set for production workloads
- [ ] NetworkPolicies restrict cross-namespace traffic
- [ ] Topology spread constraints or anti-affinity for HA
- [ ] Deployment strategy (rolling/blue-green/canary) chosen deliberately, not by default
- [ ] Helm values split per environment (staging, production)
