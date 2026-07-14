# Enterprise Portal

Internal enterprise portal for employee management, compliance tracking, and reporting.

## Stack
- **Language**: C# 12 / .NET 8 (backend), TypeScript 5.x (frontend)
- **Backend**: ASP.NET Core 8, Entity Framework Core 8, ASP.NET Core Identity
- **Frontend**: React 19, Vite 6, Ant Design 5, TanStack Query
- **Database**: SQL Server 2022 (primary), PostgreSQL 16 (analytics)
- **Cache**: Redis (distributed session cache)
- **Queue**: Apache Kafka (event streaming)
- **Auth**: Okta SSO (SAML 2.0) + OpenID Connect via ASP.NET Core Identity
- **CI/CD**: Azure DevOps Pipelines, SonarQube, Azure Artifacts, ArgoCD
- **Infrastructure**: Kubernetes on AWS EKS, Terraform
- **Monitoring**: Datadog APM, PagerDuty, Splunk

## Commands
- `dotnet build` - Build backend
- `dotnet test` - Run unit tests
- `dotnet test --filter Category=Integration` - Run integration tests (requires Docker)
- `dotnet sonarscanner begin/end` - Run SonarQube analysis
- `npm run dev --workspace=frontend` - Start frontend dev server
- `npm run build --workspace=frontend` - Production frontend build
- `npm run test --workspace=frontend` - Frontend unit tests
- `docker compose up -d` - Start local dependencies (SQL Server, Kafka, Redis)
- `dotnet ef database update` - Apply database migrations
- `./scripts/generate-api-client.sh` - Generate TypeScript API client from OpenAPI spec

## Project Structure
```
backend/
  src/Portal.Api/
    Controllers/      - REST controllers (thin, delegates to services)
    Program.cs        - Startup, DI container, middleware pipeline
  src/Portal.Application/
    Services/         - Business logic layer
    Dtos/             - Request/response DTOs with FluentValidation
    Mapping/          - AutoMapper profiles (entity <-> DTO)
  src/Portal.Domain/
    Entities/         - EF Core entities and domain objects
    Events/           - Domain events published to Kafka
  src/Portal.Infrastructure/
    Persistence/      - DbContext, EF Core configurations, migrations
    Kafka/            - Producers and consumers
    Security/         - Custom auth handlers, authorization policies
  src/Portal.Api/appsettings.{Environment}.json - Configuration per environment
  tests/              - Unit and integration tests
frontend/
  src/
    pages/            - Route-level page components
    components/       - Reusable UI components
    hooks/            - Custom React hooks
    api/              - Generated API client (OpenAPI)
    store/            - Zustand state management
    utils/            - Utility functions
```

## Compliance Requirements
- SOC 2 Type II: Audit logging for all data access and mutations.
- GDPR: Data export and deletion endpoints for user data.
- HIPAA: PHI fields encrypted at rest (AES-256) and in transit (TLS 1.3).
- Retain audit logs for 7 years. No hard deletes on regulated data.
- All API endpoints require authentication. No public endpoints.
- Role-based access control (RBAC) with four levels: Viewer, Editor, Admin, SuperAdmin.

## Conventions
- All REST endpoints versioned: `/api/v1/...`.
- DTOs validated with FluentValidation, not data annotations alone.
- AutoMapper for all entity-to-DTO conversions. No manual mapping.
- Kafka events follow CloudEvents specification.
- Database migrations must be backward-compatible (no column drops without a 2-release window).
- Feature flags via LaunchDarkly for all new features. No code-level toggles.
- Every service method that modifies data must emit an audit event.

## Security
- Okta SSO for all authentication. No local user/password storage.
- API keys for service-to-service communication (rotated quarterly).
- Secrets stored in AWS Secrets Manager. Never in environment variables or config files.
- Dependency scanning via Snyk. Block PRs with critical vulnerabilities.
- SAST via SonarQube. Quality gate: 0 critical issues, 80% coverage on new code.
- Penetration testing quarterly via external vendor.

## Environment Variables
- `ConnectionStrings__Default` - SQL Server connection string
- `ConnectionStrings__Analytics` - PostgreSQL connection string
- `OKTA_ISSUER_URI` - Okta OIDC issuer
- `OKTA_CLIENT_ID` / `CLIENT_SECRET` - OAuth2 client credentials
- `KAFKA_BOOTSTRAP_SERVERS` - Kafka broker addresses
- `REDIS_CONNECTION_STRING` - Distributed cache connection
- `DATADOG_API_KEY` - APM and logging
- `AWS_SECRETS_MANAGER_PREFIX` - Secrets namespace

## Key Decisions
| Date | Decision | Rationale |
|------|----------|-----------|
| 2024-03-01 | SQL Server over Oracle | Existing Microsoft enterprise agreement, in-house DBA team |
| 2024-06-15 | Kafka over RabbitMQ | Event sourcing requirement, compliance audit trail |
| 2024-09-01 | AutoMapper over manual mapping | Reduced boilerplate, convention-based configuration |
| 2025-01-10 | Okta over Auth0 | Corporate SSO standardization |
| 2025-04-20 | Redis over in-memory cache | Distributed session replication across AZs |
