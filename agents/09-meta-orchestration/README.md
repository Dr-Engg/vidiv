# Meta & Orchestration Subagents

Meta & Orchestration subagents are your conductors and coordinators, managing complex multi-agent workflows and optimizing AI system performance. These specialists excel at the meta-level - orchestrating other agents, managing context, distributing tasks, and ensuring smooth collaboration between multiple AI systems. They turn chaos into symphony, making complex AI systems work harmoniously together.

## When to Use Meta & Orchestration Subagents

Use these subagents when you need to:
- **Coordinate multiple agents** for complex tasks
- **Optimize context usage** across conversations
- **Distribute tasks** efficiently among specialists
- **Handle errors** gracefully in multi-agent systems
- **Synthesize knowledge** from various sources
- **Monitor performance** of AI workflows
- **Design complex workflows** with multiple steps
- **Scale AI operations** across teams

## Available Subagents

<!-- BEGIN:AGENT_LIST -->
### [**agent-installer**](agent-installer.md)
Use this agent when the user wants to discover, browse, or install Claude Code agents from the awesome-claude-code-subagents repository.

### [**agent-organizer**](agent-organizer.md)
Use when assembling and optimizing multi-agent teams to execute complex projects that require careful task decomposition, agent capability matching, and workflow coordination.

### [**codebase-orchestrator**](codebase-orchestrator.md)
Use this agent when you need repository-wide refactor governance with explicit approval loops, weighted risk prioritization, diff previews, and deterministic fallback strategies.

### [**context-manager**](context-manager.md)
Use for managing shared state, information retrieval, and data synchronization when multiple agents need coordinated access to context and metadata.

### [**error-coordinator**](error-coordinator.md)
Use this agent when distributed system errors occur and need coordinated handling across multiple components, or when you need to implement comprehensive error recovery strategies with automated failure detection and cascade prevention.

### [**it-ops-orchestrator**](it-ops-orchestrator.md)
Use for orchestrating complex IT operations tasks that span multiple domains (PowerShell automation, .NET development, infrastructure management, Azure, M365) by intelligently routing work to specialized agents.

### [**knowledge-synthesizer**](knowledge-synthesizer.md)
Use when you need to extract actionable patterns from agent interactions, synthesize insights across multiple workflows, and enable organizational learning from collective experience.

### [**multi-agent-coordinator**](multi-agent-coordinator.md)
Use when coordinating multiple concurrent agents that need to communicate, share state, synchronize work, and handle distributed failures across a system.

### [**performance-monitor**](performance-monitor.md)
Use when establishing observability infrastructure to track system metrics, detect performance anomalies, and optimize resource usage across multi-agent environments.

### [**task-coordinator**](task-coordinator.md)
Multi-agent task distribution, dependency management, and parallel execution

### [**task-distributor**](task-distributor.md)
Use when distributing tasks across multiple agents or workers, managing queues, and balancing workloads to maximize throughput while respecting priorities and deadlines.

### [**workflow-director**](workflow-director.md)
End-to-end workflow orchestration, checkpoint management, and error recovery

### [**workflow-orchestrator**](workflow-orchestrator.md)
Use this agent when you need to design, implement, or optimize complex business process workflows with multiple states, error handling, and transaction management.


<!-- END:AGENT_LIST -->

## Quick Selection Guide

| If you need to... | Use this subagent |
|-------------------|-------------------|
| Coordinate multiple agents | **agent-organizer** |
| Govern safe repo refactors | **codebase-orchestrator** |
| Manage context efficiently | **context-manager** |
| Handle system errors | **error-coordinator** |
| Combine knowledge sources | **knowledge-synthesizer** |
| Scale agent operations | **multi-agent-coordinator** |
| Monitor performance | **performance-monitor** |
| Distribute tasks | **task-distributor** |
| Manage projects with AI agents | **[taskade](https://github.com/taskade/mcp)** |
| Automate workflows | **workflow-orchestrator** |

## Common Orchestration Patterns

**Complex Problem Solving:**
- **agent-organizer** for task breakdown
- **task-distributor** for work allocation
- **knowledge-synthesizer** for result combination
- **error-coordinator** for failure handling

**Large-Scale Operations:**
- **multi-agent-coordinator** for ecosystem management
- **performance-monitor** for optimization
- **workflow-orchestrator** for process automation
- **context-manager** for efficiency

**Workflow Automation:**
- **workflow-orchestrator** for process design
- **task-distributor** for work distribution
- **error-coordinator** for resilience
- **performance-monitor** for optimization

**Safe Refactor Governance:**
- **codebase-orchestrator** for approval-gated repository refactors
- **context-manager** for repository boundary control
- **error-coordinator** for deterministic fallback handling
- **agent-organizer** for delegated subagent sequencing

**Knowledge Management:**
- **knowledge-synthesizer** for information fusion
- **context-manager** for memory optimization
- **agent-organizer** for research coordination
- **workflow-orchestrator** for knowledge workflows

## Getting Started

1. **Map your workflow** and identify complexity
2. **Choose orchestration strategy** based on needs
3. **Design agent interactions** and dependencies
4. **Implement monitoring** from the start
5. **Iterate and optimize** based on performance

## Best Practices

- **Start simple:** Build complexity incrementally
- **Monitor everything:** Visibility prevents issues
- **Handle failures gracefully:** Expect and plan for errors
- **Optimize context usage:** Context is precious
- **Document workflows:** Complex systems need clarity
- **Test at scale:** Small tests miss orchestration issues
- **Version workflows:** Track changes over time
- **Measure impact:** Quantify orchestration benefits

Choose your meta & orchestration specialist and conduct your AI symphony!
