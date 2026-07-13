---
name: docker-best-practices
description: Docker best practices including multi-stage builds, compose patterns, image optimization, and security
---

# Docker Best Practices

## Multi-Stage Build

```dockerfile
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
RUN addgroup -g 1001 -S appgroup && adduser -S -u 1001 -G appgroup appuser
COPY --from=deps /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY --from=build /app/package.json ./
USER appuser
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://localhost:3000/healthz || exit 1
CMD ["node", "dist/server.js"]
```

Three stages, three jobs: `deps` installs only production dependencies, `build` installs everything (including dev deps/compilers) and produces `dist/`, and `runtime` copies the two outputs it actually needs and discards the rest. Nothing from the `build` stage's `node_modules` (webpack, TypeScript, test runners) ever reaches the final image — that's the actual security and size win of multi-stage builds, not just "fewer `RUN` lines." Fewer packages in the final image means a smaller attack surface and fewer CVEs a scanner will flag.

Layer caching drives the instruction order: `COPY package.json package-lock.json ./` happens *before* `COPY . .`. Docker caches each layer keyed on the instruction plus a hash of what it copies; if only application source changed, the lockfile-copy and `npm ci` layers still hit cache and are skipped entirely, so a routine code change doesn't pay for a full dependency reinstall. Reverse the order (copy everything, then install) and every source edit invalidates the install layer too. `npm ci --omit=dev` is the current flag for a production-only install (`--only=production` still works on older npm but is deprecated).

## Python Multi-Stage

```dockerfile
FROM python:3.12-slim AS builder
WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home appuser
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY . .
USER appuser
CMD ["gunicorn", "app:create_app()", "-b", "0.0.0.0:8000", "-w", "4"]
```

The venv is built in one stage and copied wholesale into the slim runtime stage, so build-only tooling (`gcc`, wheel caches) never lands in the final image. `app:create_app()` is gunicorn's application-factory syntax — since 20.1, a trailing `()` in the app spec tells gunicorn to call that callable and use its return value as the WSGI app, no separate `--factory` flag needed.

## Docker Compose

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
      target: runtime
    ports:
      - "3000:3000"
    environment:
      - DATABASE_URL=postgres://user:pass@db:5432/app
      - REDIS_URL=redis://cache:6379
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_started
    restart: unless-stopped
    mem_limit: 512m
    cpus: 0.5

  db:
    image: postgres:16-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data
    environment:
      POSTGRES_DB: app
      POSTGRES_USER: user
      POSTGRES_PASSWORD: pass
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U user -d app"]
      interval: 5s
      timeout: 3s
      retries: 5

  cache:
    image: redis:7-alpine
    command: redis-server --maxmemory 128mb --maxmemory-policy allkeys-lru

volumes:
  pgdata:
```

`depends_on: condition: service_healthy` blocks `api` from starting until `db`'s `HEALTHCHECK` reports healthy — without a healthcheck, `depends_on` only waits for the container to *start*, not for Postgres inside it to accept connections, and the app would race Postgres's init scripts on cold starts. Resource limits are set with the top-level `mem_limit`/`cpus` keys, not `deploy.resources.limits` — the `deploy` block is a Swarm-mode construct, and plain `docker compose up` (non-Swarm) silently ignores most of it. Capping each service's memory/CPU is also an application of the **Bulkhead pattern**: partitioning finite resources per component so one runaway container (a memory leak in `api`) can't starve the others on the same host — the failure is contained to its own compartment instead of taking down the whole node.

## .dockerignore

```
node_modules
.git
.env*
*.md
docker-compose*.yml
.github
coverage
dist
```

An `.dockerignore` does two things independently of secrets hygiene: it shrinks the build context shipped to the Docker daemon/BuildKit (a stray `node_modules` can be hundreds of MB sent over on every build), and it stops irrelevant file changes (editor swap files, `dist/` from a previous local build) from busting layer cache on a `COPY . .` step.

## Image Optimization

```bash
# Layer-by-layer size breakdown
docker history --human --no-trunc <image>

# Interactive layer explorer
dive <image>

# Cache package-manager downloads across builds without baking them into a layer
# (BuildKit only, add `# syntax=docker/dockerfile:1` at the top of the Dockerfile)
RUN --mount=type=cache,target=/root/.npm npm ci

# Multi-arch build and push in one step
docker buildx build --platform linux/amd64,linux/arm64 -t registry/app:1.0 --push .
```

`--mount=type=cache` gives you a persistent cache directory across builds (speeding up `npm ci`/`pip install`/`apt`) without that cache ending up baked into an image layer — it's a build-time-only mount, distinct from the final image's layers.

## Anti-Patterns

- Running as root inside the container (no `USER` directive)
- Using `ADD` where `COPY` suffices — `ADD` auto-extracts local tarballs and fetches remote URLs, both surprising behaviors for a "copy a file" instruction
- Baking secrets into `ENV` or `ARG` in the Dockerfile — both persist in the image history and are readable via `docker history`/`docker inspect`
- Floating base image tags (`FROM node:latest`) — breaks reproducible builds and silently changes what ships
- Missing `.dockerignore`, bloating build context and cache invalidation
- Setting resource limits under `deploy:` and expecting them to apply outside Swarm

## Checklist

- [ ] Multi-stage build separates build tooling from the runtime image
- [ ] Non-root `USER` set in the final stage
- [ ] Base images pinned to specific tags (`node:22-alpine`, not `node:latest`)
- [ ] `.dockerignore` excludes `.git`, `node_modules`, `.env*`
- [ ] `HEALTHCHECK` defined and used by `depends_on: condition: service_healthy`
- [ ] Production image ships no compilers, dev dependencies, or test files
- [ ] Compose resource limits use `mem_limit`/`cpus`, not `deploy.resources` (unless targeting Swarm)
- [ ] Secrets injected via build secrets (`--secret`) or runtime mounts, never `ENV`
