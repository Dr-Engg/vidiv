---
name: devops-automation
description: CI/CD pipeline design with GitHub Actions, Docker, Kubernetes, Helm, and GitOps patterns
---

# DevOps Automation

This is the end-to-end shape of a deploy pipeline: build and test in CI, package as a container, describe the desired cluster state as manifests/Helm, and let GitOps continuously reconcile the cluster to match Git. Each stage below is one link in that chain.

## GitHub Actions Workflow

```yaml
name: CI/CD
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: 'npm' }
      - run: npm ci
      - run: npm run lint

  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        node-version: [20, 22]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: ${{ matrix.node-version }}, cache: 'npm' }
      - run: npm ci
      - run: npm test -- --coverage
      - uses: actions/upload-artifact@v4
        with: { name: coverage-${{ matrix.node-version }}, path: coverage/ }

  deploy:
    runs-on: ubuntu-latest
    needs: [lint, test]
    if: github.ref == 'refs/heads/main'
    environment: production
    steps:
      - uses: actions/checkout@v4
      - run: ./deploy.sh
```

Key points:
- `concurrency` cancels a still-running CI for a commit that's already been superseded by a newer push to the same ref
- `lint` and `test` run independently (no `needs` between them); only `deploy` waits on both, since that's the only point where you actually need both signals before proceeding
- Dependency caching comes from `setup-node`'s built-in `cache` option, not a hand-rolled cache step
- `environment: production` is what makes GitHub enforce any configured protection rules (required reviewers, wait timers) on `deploy`
- The version matrix in `test` catches Node-version-specific regressions before they ship, at the cost of running the test suite twice per push

## Docker Multi-Stage Build

```dockerfile
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

FROM node:22-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runner
WORKDIR /app
RUN addgroup -g 1001 -S appgroup && adduser -S -u 1001 -G appgroup appuser
COPY --from=deps /app/node_modules ./node_modules
COPY --from=builder /app/dist ./dist
COPY --from=builder /app/package.json ./
USER appuser
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://localhost:3000/health || exit 1
CMD ["node", "dist/server.js"]
```

Rules:
- Pin base image tags; never build against `latest`, which is a moving target that breaks reproducibility
- Run as a non-root user
- Copy only the two build outputs (`node_modules`, `dist`) the runtime stage needs — nothing from the builder's toolchain
- `HEALTHCHECK` lets Docker (and anything reading container health, like Compose's `depends_on: condition: service_healthy`) know when the process inside is actually ready, not just running
- `.dockerignore` keeps `node_modules`, `.git`, and tests out of the build context

## Kubernetes Deployment Manifest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-server
  labels: { app: api-server }
spec:
  replicas: 3
  selector:
    matchLabels: { app: api-server }
  strategy:
    type: RollingUpdate
    rollingUpdate: { maxSurge: 1, maxUnavailable: 0 }
  template:
    metadata:
      labels: { app: api-server }
    spec:
      containers:
        - name: api
          image: registry.example.com/api:v1.2.3
          ports: [{ containerPort: 3000 }]
          resources:
            requests: { cpu: 100m, memory: 128Mi }
            limits: { cpu: 500m, memory: 512Mi }
          readinessProbe:
            httpGet: { path: /health, port: 3000 }
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet: { path: /health, port: 3000 }
            initialDelaySeconds: 15
            periodSeconds: 20
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef: { name: api-secrets, key: database-url }
```

`maxUnavailable: 0` guarantees the rolling update never drops below `replicas` healthy pods — it only adds up to `maxSurge` extra pods and waits for them to pass readiness before removing an old one, trading rollout speed for zero-downtime. Note readiness fires with a shorter initial delay (5s) than liveness (15s): you want the pod pulled out of/into service traffic quickly as it warms up, but you don't want liveness restarting a container that's merely slow to start.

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
image:
  repository: registry.example.com/api
  tag: "1.2.3"          # pin a real version — templates can fall back to .Chart.AppVersion, never "latest"
  pullPolicy: IfNotPresent
resources:
  requests: { cpu: 100m, memory: 128Mi }
  limits: { cpu: 500m, memory: 512Mi }
ingress:
  enabled: true
  host: api.example.com
autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilization: 70
```

Use `values-{env}.yaml` overrides layered on top of `values.yaml` per environment. Lint charts with `helm lint`, and render+diff with `helm template -f values-production.yaml chart/ | kubectl diff -f -` before an actual `helm upgrade`, so you see exactly what would change first.

## ArgoCD GitOps Pattern

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: api-server
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/org/k8s-manifests
    targetRevision: main
    path: apps/api-server
  destination:
    server: https://kubernetes.default.svc
    namespace: production
  syncPolicy:
    automated: { prune: true, selfHeal: true }
    syncOptions: [CreateNamespace=true]
```

GitOps is the same reconciliation-loop idea Kubernetes controllers use, applied one level up: ArgoCD continuously diffs the live cluster against what's declared in Git and converges toward it, rather than reacting to a one-off `kubectl apply`. `selfHeal: true` means a manual `kubectl edit` against a synced resource gets reverted on the next reconcile — the cluster has exactly one writable source of truth (Git), and any drift is treated as an error to correct, not a state to preserve. `prune: true` extends that to deletions: remove a manifest from Git and ArgoCD deletes the corresponding cluster object. Together they make "someone SSHed in and patched prod" structurally impossible to sustain — the fix is to change Git, not the cluster.

GitOps principles:
- Git is the single source of truth for cluster state; no direct `kubectl apply` against production
- All changes land via PR review before ArgoCD picks them up
- Separate the application source repo from the deployment-manifests repo, so a deploy is a manifest-repo commit (fast, auditable) independent of a rebuild

## Monitoring Stack

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: api-server
spec:
  selector:
    matchLabels: { app: api-server }
  endpoints:
    - port: metrics
      interval: 15s
      path: /metrics
```

Key metrics to expose:
- `http_request_duration_seconds` (histogram) — latency by route and status, also the source of request rate and error rate
- `http_requests_total` (counter) — request count by route and status
- `process_resident_memory_bytes` (gauge) — memory usage against the pod's `limits.memory`
- `db_query_duration_seconds` (histogram) — database query latency, to separate "the API is slow" from "the database is slow"

Alerting starting points: error rate > 1% over 5m, p99 latency > 2s over 10m, memory > 80% of `limits.memory` (headroom before an OOM-kill), and pod restarts > 3 within 10 minutes — that restart threshold specifically targets `CrashLoopBackOff`-grade instability rather than the occasional single restart from a node reschedule, which isn't itself an incident. See the monitoring-observability skill for how to express these correctly in PromQL (aggregating away high-cardinality labels before the ratio/quantile, not after).

## Pipeline Best Practices

1. Keep CI under ~10 minutes — parallelize independent jobs and cache aggressively; every minute added is a minute of context-switch risk for whoever's waiting on the result
2. Run lint/typecheck before or alongside tests, never after — they're cheaper and catch a large class of failures before spending time on a full test run
3. Use ephemeral, per-PR preview environments so review happens against a running system, not just a diff
4. Pin third-party Action versions to a commit SHA, not a mutable tag — a compromised tag is a supply-chain attack vector. GitHub's own `actions/*` (as used above) are the usual exception: tracked by major-version tag with Dependabot auto-updating the pin, since GitHub itself vouches for that namespace. Treat any non-GitHub marketplace action as untrusted until it's pinned to a full SHA
5. Store secrets in the CI platform's secret store, never in workflow files
6. Use OIDC federation for cloud provider auth instead of long-lived access keys checked into CI config
7. Tag images with the git SHA (or a semantic version resolved from it), never `latest` — the same rule the Helm chart's `values.yaml` follows above
8. Run image vulnerability scans (Trivy, Snyk, Grype) in CI, before a build is pushed to a registry
