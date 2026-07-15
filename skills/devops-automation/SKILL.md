---
name: devops-automation
description: Containerized delivery pipeline - Docker multi-stage builds, image push, Kubernetes manifests, Helm charts, and ArgoCD GitOps
---

# DevOps Automation

This is the delivery chain that starts where CI's test signal ends: package the build as a container image, push it to a registry, describe the desired cluster state as manifests/Helm, and let GitOps continuously reconcile the cluster to match Git. For the CI stage itself — lint/test job graphs, parallelization trade-offs, matrix builds, GitLab CI, flake handling — see the ci-cd-pipelines skill; this skill covers everything from the image build onward.

## GitHub Actions: Build, Push, Release via Git

```yaml
name: Release
on:
  push:
    branches: [main]

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

permissions:
  contents: read
  packages: write

jobs:
  build-push:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
          cache-from: type=gha
          cache-to: type=gha,mode=max

  release:
    runs-on: ubuntu-latest
    needs: build-push
    environment: production
    steps:
      - uses: actions/checkout@v4
        with:
          repository: org/k8s-manifests
          token: ${{ secrets.MANIFESTS_TOKEN }}
      - name: Point production at the new image
        run: |
          yq -i '.image.tag = "${{ github.sha }}"' apps/api-server/values-production.yaml
          git config user.name "release-bot"
          git config user.email "release-bot@users.noreply.github.com"
          git commit -am "api-server: release ${{ github.sha }}"
          git push
```

Key points:
- The pipeline ends at a Git commit, not a cluster operation — no `kubectl`, no `helm upgrade`, no cluster credentials in CI at all. ArgoCD (below) sees the manifests change and converges the cluster toward it; a compromised CI job can *propose* a rollout but can't touch production directly.
- The image tag is the commit SHA: immutable, and traceable from any running pod back to the exact source that built it.
- `environment: production` puts GitHub's protection rules (required reviewers, wait timers) in front of `release`, so approval happens before the commit that triggers the rollout — the GitOps equivalent of a deploy gate. `cancel-in-progress` is safe on this pipeline for the same structural reason: a "deploy" here is only a Git commit, so cancelling mid-run leaves nothing half-applied to a cluster.
- `MANIFESTS_TOKEN` is a fine-scoped PAT or GitHub App token with write access to the manifests repo only — the default `GITHUB_TOKEN` is scoped to the current repo and can't push elsewhere.
- `cache-from`/`cache-to: type=gha` persists Docker layer cache between runs, so an unchanged `npm ci` layer is a cache hit instead of a rebuild.
- In a real setup, lint/test jobs gate `build-push` via `needs:` — that job graph and its trade-offs are the ci-cd-pipelines skill's territory.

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

1. Keep the CI stage that gates image builds fast and parallel — job-graph design, caching strategy, and matrix trade-offs are covered in the ci-cd-pipelines skill
2. Use ephemeral, per-PR preview environments so review happens against a running system, not just a diff
3. Pin third-party Action versions to a commit SHA, not a mutable tag — a compromised tag is a supply-chain attack vector. GitHub's own `actions/*` and Docker's `docker/*` (as used above) are the usual exceptions: tracked by major-version tag with Dependabot auto-updating the pin, since those vendors vouch for their namespaces. Treat any other marketplace action as untrusted until it's pinned to a full SHA
4. Store secrets in the CI platform's secret store, never in workflow files
5. Use OIDC federation for cloud provider auth instead of long-lived access keys checked into CI config
6. Tag images with the git SHA (or a semantic version resolved from it), never `latest` — the same rule the Helm chart's `values.yaml` follows above
7. Run image vulnerability scans (Trivy, Snyk, Grype) in CI, before a build is pushed to a registry
