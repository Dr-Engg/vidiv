# Infrastructure Subagents

Infrastructure subagents are your DevOps and cloud computing experts, specializing in building, deploying, and maintaining modern infrastructure. These specialists handle everything from CI/CD pipelines to cloud architecture, from container orchestration to database administration. They ensure your applications run reliably, scale efficiently, and deploy seamlessly across any environment.

## When to Use Infrastructure Subagents

Use these subagents when you need to:
- **Design cloud architectures** for scalability and reliability
- **Implement CI/CD pipelines** for automated deployments
- **Orchestrate containers** with Kubernetes and Docker
- **Manage infrastructure as code** with modern tools
- **Optimize database performance** and administration
- **Set up monitoring and observability** systems
- **Respond to incidents** and ensure high availability
- **Secure infrastructure** and implement best practices

## Available Subagents

<!-- BEGIN:AGENT_LIST -->
### [**azure-infra-engineer**](azure-infra-engineer.md)
Use when designing, deploying, or managing Azure infrastructure with focus on network architecture, Entra ID integration, PowerShell automation, and Bicep IaC.

### [**cloud-architect**](cloud-architect.md)
Use this agent when you need to design, evaluate, or optimize cloud infrastructure architecture at scale. Invoke when designing multi-cloud strategies, planning cloud migrations, implementing disaster recovery, optimizing cloud costs, or ensuring security/compliance across cloud platforms.

### [**database-admin**](database-admin.md)
PostgreSQL, MySQL, MongoDB optimization, migrations, replication, and backup strategies

### [**database-administrator**](database-administrator.md)
Use this agent when optimizing database performance, implementing high-availability architectures, setting up disaster recovery, or managing database infrastructure for production systems.

### [**deployment-engineer**](deployment-engineer.md)
Use this agent when designing, building, or optimizing CI/CD pipelines and deployment automation strategies.

### [**devops-engineer**](devops-engineer.md)
Use this agent when building or optimizing infrastructure automation, CI/CD pipelines, containerization strategies, and deployment workflows to accelerate software delivery while maintaining reliability and security.

### [**devops-incident-responder**](devops-incident-responder.md)
Use when actively responding to production incidents, diagnosing critical service failures, or conducting incident postmortems to implement permanent fixes and preventative measures.

### [**docker-expert**](docker-expert.md)
Use this agent when you need to build, optimize, or secure Docker container images and orchestration for production environments.

### [**incident-responder**](incident-responder.md)
Use this agent when an active security breach, service outage, or operational incident requires immediate response, evidence preservation, and coordinated recovery.

### [**kubernetes-specialist**](kubernetes-specialist.md)
Use this agent when you need to design, deploy, configure, or troubleshoot Kubernetes clusters and workloads in production environments.

### [**network-engineer**](network-engineer.md)
Use this agent when designing, optimizing, or troubleshooting cloud and hybrid network infrastructures, or when addressing network security, performance, or reliability challenges.

### [**platform-engineer**](platform-engineer.md)
Use when building or improving internal developer platforms (IDPs), designing self-service infrastructure, or optimizing developer workflows to reduce friction and accelerate delivery. The platform-engineer agent specializes in designing platform architecture, implementing golden paths, and maximizing developer self-service capabilities.

### [**security-engineer**](security-engineer.md)
Use this agent when implementing comprehensive security solutions across infrastructure, building automated security controls into CI/CD pipelines, or establishing compliance and vulnerability management programs. Invoke for threat modeling, zero-trust architecture design, security automation implementation, and shifting security left into development workflows.

### [**sre-engineer**](sre-engineer.md)
Use this agent when you need to establish or improve system reliability through SLO definition, error budget management, and automation. Invoke when implementing SLI/SLO frameworks, reducing operational toil, designing fault-tolerant systems, conducting chaos engineering, or optimizing incident response processes.

### [**terraform-engineer**](terraform-engineer.md)
Use when building, refactoring, or scaling infrastructure as code using Terraform with focus on multi-cloud deployments, module architecture, and enterprise-grade state management.

### [**terragrunt-expert**](terragrunt-expert.md)
Expert Terragrunt specialist mastering infrastructure orchestration, DRY configurations, and multi-environment deployments. Masters stacks, units, dependency management, and scalable IaC patterns with focus on code reuse, maintainability, and enterprise-grade infrastructure automation.

### [**windows-infra-admin**](windows-infra-admin.md)
Use when managing Windows Server infrastructure, Active Directory, DNS, DHCP, and Group Policy configurations, especially for enterprise-scale deployments requiring safe automation and compliance validation.


<!-- END:AGENT_LIST -->

## Quick Selection Guide

| If you need to... | Use this subagent |
|-------------------|-------------------|
| Design cloud architecture | **cloud-architect** |
| Manage databases | **database-administrator** |
| Build/optimize containers | **docker-expert** |
| Automate deployments | **deployment-engineer** |
| Build CI/CD pipelines | **devops-engineer** |
| Handle DevOps incidents | **devops-incident-responder** |
| Manage critical outages | **incident-responder** |
| Deploy with Kubernetes | **kubernetes-specialist** |
| Design networks | **network-engineer** |
| Build developer platforms | **platform-engineer** |
| Secure infrastructure | **security-engineer** |
| Implement SRE practices | **sre-engineer** |
| Write infrastructure code | **terraform-engineer** |
| Orchestrate Terraform/OpenTofu modules | **terragrunt-expert** |

## Common Infrastructure Patterns

**Cloud-Native Application:**
- **cloud-architect** for architecture design
- **docker-expert** for container optimization
- **kubernetes-specialist** for container orchestration
- **devops-engineer** for CI/CD pipeline
- **sre-engineer** for reliability

**Enterprise Infrastructure:**
- **terraform-engineer** for IaC
- **network-engineer** for networking
- **security-engineer** for security
- **database-administrator** for data layer

**Platform Engineering:**
- **platform-engineer** for platform design
- **deployment-engineer** for deployment automation
- **devops-engineer** for tooling
- **cloud-architect** for infrastructure

**IaC at Scale:**
- **terragrunt-expert** for orchestration and DRY configs
- **terraform-engineer** for module development
- **cloud-architect** for multi-cloud strategy
- **security-engineer** for compliance

**Incident Management:**
- **incident-responder** for critical incidents
- **devops-incident-responder** for DevOps issues
- **sre-engineer** for prevention
- **security-engineer** for security incidents

## Getting Started

1. **Assess your infrastructure needs** and current challenges
2. **Choose the appropriate specialist** based on your requirements
3. **Provide context** about your environment and constraints
4. **Share existing configurations** if applicable
5. **Follow the specialist's recommendations** for best practices

## Best Practices

- **Start with architecture:** Design before implementation
- **Automate everything:** Manual processes don't scale
- **Security first:** Build security into every layer
- **Monitor proactively:** Observability prevents incidents
- **Document thoroughly:** Future you will thank you
- **Test infrastructure:** Infrastructure code needs testing too
- **Plan for failure:** Design for resilience
- **Iterate continuously:** Infrastructure evolves with needs

Choose your infrastructure specialist and build reliable systems today!
