---
name: ci-cd-pipelines
description: CI/CD pipeline patterns for GitHub Actions, GitLab CI, testing strategies, and deployment automation
---

# CI/CD Pipelines

This skill covers the CI job graph itself — lint/test/deploy ordering, parallelization trade-offs, caching, matrix builds, and flake handling — on GitHub Actions and GitLab CI. For what happens after the tests pass in a containerized setup (image build and push, Kubernetes manifests, Helm, ArgoCD GitOps), see the devops-automation skill.

## GitHub Actions Workflow

```yaml
name: CI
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
        with: { node-version: 22, cache: npm }
      - run: npm ci
      - run: npm run lint
      - run: npm run typecheck

  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_DB: test
          POSTGRES_USER: test
          POSTGRES_PASSWORD: test
        ports: ["5432:5432"]
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: npm }
      - run: npm ci
      - run: npm test -- --coverage
        env:
          DATABASE_URL: postgres://test:test@localhost:5432/test
      - uses: codecov/codecov-action@v4
        with: { token: ${{ secrets.CODECOV_TOKEN }} }

  deploy:
    runs-on: ubuntu-latest
    needs: [lint, test]
    if: github.ref == 'refs/heads/main'
    environment: production
    steps:
      - uses: actions/checkout@v4
      - run: ./scripts/deploy.sh
```

`lint` and `test` here have no `needs` between them — they start together as soon as the workflow triggers, so wall-clock CI time is `max(lint, test)` instead of `lint + test`. `deploy` is the only job gated by `needs: [lint, test]`, since it's the one step where paying for both signals before proceeding actually matters. The alternative — chaining `test: needs: lint` — buys you cheaper CI (skip the test job's runner-minutes if lint already failed) at the cost of slower feedback on genuinely independent failures; it's the right call when test runners are expensive or slow and lint failures are common, wrong when lint is fast and you want maximum parallel feedback. Pick based on which resource you're optimizing: wall-clock time or compute spend.

`concurrency.group` keyed on workflow+ref means a second push to the same branch cancels the still-running CI for the previous push (`cancel-in-progress: true`) — you never pay for or wait on a superseded commit's pipeline, and you can't accidentally deploy an older commit that happens to finish after a newer one.

## GitLab CI Pipeline

```yaml
stages: [validate, test, build, deploy]

variables:
  NODE_IMAGE: node:22-alpine

lint:
  stage: validate
  image: $NODE_IMAGE
  cache:
    key: $CI_COMMIT_REF_SLUG
    paths: [node_modules/]
  script:
    - npm ci
    - npm run lint
    - npm run typecheck

test:
  stage: test
  image: $NODE_IMAGE
  services:
    - postgres:16
  variables:
    POSTGRES_DB: test
    POSTGRES_USER: test
    POSTGRES_PASSWORD: test
    DATABASE_URL: postgres://test:test@postgres:5432/test
  script:
    - until nc -z postgres 5432; do echo "waiting for postgres"; sleep 1; done
    - npm ci
    - npm test -- --coverage
  coverage: '/Statements\s*:\s*(\d+\.?\d*)%/'
  artifacts:
    reports:
      junit: coverage/junit.xml
      coverage_report:
        coverage_format: cobertura
        path: coverage/cobertura.xml

build:
  stage: build
  image: docker:24
  services: [docker:24-dind]
  variables:
    DOCKER_HOST: tcp://docker:2375
    DOCKER_TLS_CERTDIR: ""
  script:
    - docker login -u "$CI_REGISTRY_USER" -p "$CI_REGISTRY_PASSWORD" "$CI_REGISTRY"
    - docker build -t $CI_REGISTRY_IMAGE:$CI_COMMIT_SHA .
    - docker push $CI_REGISTRY_IMAGE:$CI_COMMIT_SHA
  rules:
    - if: $CI_COMMIT_BRANCH == "main"

deploy:
  stage: deploy
  environment:
    name: production
    url: https://app.example.com
  script:
    - ./deploy.sh $CI_COMMIT_SHA
  rules:
    - if: $CI_COMMIT_BRANCH == "main"
      when: manual
```

Two things the official `postgres` image needs to actually boot: `POSTGRES_PASSWORD` (or `POSTGRES_HOST_AUTH_METHOD=trust`) — start the container without either and it refuses to initialize — and `POSTGRES_USER`/`POSTGRES_DB` if your `DATABASE_URL` references a non-default user/database, since those only get created by the entrypoint's first-boot init script when set explicitly. Unlike GitHub Actions' `services`, GitLab CI has no built-in `--health-cmd`/`--health-retries` equivalent — the runner starts the service container and moves on, it does not wait for Postgres inside it to actually accept connections. Skip the `until nc -z postgres 5432; ...` wait loop in `test.script` and you get an intermittent "connection refused" on whichever run happens to reach `npm test` before Postgres finishes initializing — a flaky failure that's easy to mistake for a real test bug. The `build` stage also needs an explicit `docker login` before `docker push` — Docker-in-Docker doesn't inherit any ambient registry credentials, and GitLab only *predefines* `$CI_REGISTRY_USER`/`$CI_REGISTRY_PASSWORD` as variables; you still have to use them. It also needs `DOCKER_HOST`/`DOCKER_TLS_CERTDIR` set: the `docker` CLI in the `docker:24` job image and the daemon in the separate `docker:24-dind` service container don't share a socket automatically, so without pointing `DOCKER_HOST` at the `docker` service alias, `docker build` fails immediately with "Cannot connect to the Docker daemon."

`stages: [validate, test, build, deploy]` defines strict ordering — every job in `test` waits for every job in `validate` to succeed, by stage, not by individual job dependency (use `needs:` between specific jobs if you want to break out of strict stage ordering and run things across stages concurrently, GitLab's equivalent of the GitHub Actions parallel-job pattern above).

## Reusable GitHub Action

```yaml
# .github/actions/setup/action.yml
name: Setup
description: Install dependencies and cache
inputs:
  node-version:
    default: "22"
runs:
  using: composite
  steps:
    - uses: actions/setup-node@v4
      with: { node-version: ${{ inputs.node-version }}, cache: npm }
    - run: npm ci
      shell: bash
```

```yaml
# Usage in workflow
steps:
  - uses: actions/checkout@v4
  - uses: ./.github/actions/setup
  - run: npm test
```

## Matrix Strategy

```yaml
test:
  strategy:
    fail-fast: false
    matrix:
      node: [20, 22]
      os: [ubuntu-latest, macos-latest]
  runs-on: ${{ matrix.os }}
  steps:
    - uses: actions/checkout@v4
    - uses: actions/setup-node@v4
      with: { node-version: ${{ matrix.node }} }
    - run: npm ci && npm test
```

`fail-fast` defaults to `true`, which cancels every other in-progress matrix combination the moment any one fails — cheap, but you only ever learn about the first failure, and have to re-run to discover if node 20 *also* fails on macOS. `fail-fast: false` lets all four combinations run to completion so a single push surfaces every failing combination at once, at the cost of burning runner-minutes on combinations you might already suspect are broken. For a 2x2 matrix that's a small trade; for a 6x6 one it's a real cost decision.

## Retrying Flaky Steps

```yaml
- name: E2E tests (retry on flake)
  run: |
    n=0
    until [ "$n" -ge 3 ]; do
      npm run test:e2e && exit 0
      n=$((n + 1))
      sleep $((2 ** n))   # 2s, 4s, 8s — exponential backoff between attempts
    done
    exit 1
```

This is **retry with exponential backoff**, the same resiliency pattern used for network calls, applied to a CI step: a genuinely flaky browser/e2e test gets a bounded number of retries with growing delay between them (so a transient resource contention issue — a port not yet free, a container not yet ready — has time to clear) instead of either failing the whole pipeline on first flake or masking a real regression with unlimited retries. Reach for this only on tests with a known flake source you haven't fixed yet, not as a substitute for fixing a genuinely broken test.

## Anti-Patterns

- Not caching dependencies (npm, pip, cargo) between runs
- Chaining independent jobs (lint → test) sequentially by default when the goal is fastest feedback, not cheapest compute
- Storing secrets in workflow files instead of repository/environment secrets
- Missing `concurrency` groups, letting rapid pushes pile up redundant runs
- `fail-fast: true` (the default) on a matrix you're actively debugging across versions/OSes
- Pushing container images without ever calling `docker login`, or relying on an implicit login that isn't actually configured
- Deploying without an approval gate or environment protection rule

## Checklist

- [ ] Dependencies cached between CI runs
- [ ] Concurrency groups cancel stale pipeline runs
- [ ] Lint, typecheck, and test run as parallel jobs unless compute cost specifically argues for sequential gating
- [ ] Database services define both a healthcheck and the credentials the app's connection string expects
- [ ] Registry login happens explicitly before any image push
- [ ] Coverage reports uploaded and tracked
- [ ] Deploy job requires approval for production
- [ ] Reusable actions/templates extract common setup steps
- [ ] Secrets stored in the CI platform, never in code
