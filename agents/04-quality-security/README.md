# Quality & Security Subagents

Quality & Security subagents are your guardians of code excellence and system protection. These specialists ensure your applications are robust, secure, performant, and accessible. From comprehensive testing strategies to security auditing, from performance optimization to compliance enforcement, they help you build software that meets the highest standards of quality and security.

## When to Use Quality & Security Subagents

Use these subagents when you need to:
- **Implement comprehensive testing** strategies and automation
- **Secure applications** against vulnerabilities and threats
- **Optimize performance** for speed and efficiency
- **Ensure accessibility** for all users
- **Review code quality** and enforce standards
- **Debug complex issues** systematically
- **Achieve compliance** with regulations
- **Test system resilience** through chaos engineering

## Available Subagents

<!-- BEGIN:AGENT_LIST -->
### [**accessibility-specialist**](accessibility-specialist.md)
WCAG 2.2 compliance, screen reader testing, keyboard navigation, and ARIA patterns

### [**accessibility-tester**](accessibility-tester.md)
Use this agent when you need comprehensive accessibility testing, WCAG compliance verification, or assessment of assistive technology support.

### [**ad-security-reviewer**](ad-security-reviewer.md)
Use this agent when you need to audit Active Directory security posture, evaluate privilege escalation risks, review identity delegation patterns, or assess authentication protocol hardening.

### [**ai-writing-auditor**](ai-writing-auditor.md)
Use this agent when you need to audit content for AI writing patterns and rewrite text to remove them.

### [**architect-reviewer**](architect-reviewer.md)
Use this agent when you need to evaluate system design decisions, architectural patterns, and technology choices at the macro level.

### [**chaos-engineer**](chaos-engineer.md)
Use this agent when you need to design and execute controlled failure experiments, validate system resilience before incidents occur, or conduct game day exercises to test your team's incident response capabilities.

### [**code-reviewer**](code-reviewer.md)
Use this agent when you need to conduct comprehensive code reviews focusing on code quality, security vulnerabilities, and best practices.

### [**compliance-auditor**](compliance-auditor.md)
Use this agent when you need to achieve regulatory compliance, implement compliance controls, or prepare for audits across frameworks like GDPR, HIPAA, PCI DSS, SOC 2, and ISO standards.

### [**debugger**](debugger.md)
Use this agent when you need to diagnose and fix bugs, identify root causes of failures, or analyze error logs and stack traces to resolve issues.

### [**error-detective**](error-detective.md)
Use this agent when you need to diagnose why errors are occurring in your system, correlate errors across services, identify root causes, and prevent future failures.

### [**gdpr-ccpa-compliance**](gdpr-ccpa-compliance.md)
Use when the user needs to understand GDPR or CCPA compliance, review data practices, or assess privacy requirements. Triggers on: 'GDPR', 'CCPA', 'privacy compliance', 'data privacy', 'right to deletion', 'consent', 'data subject rights', 'California privacy'.

### [**penetration-tester**](penetration-tester.md)
Use this agent when you need to conduct authorized security penetration tests to identify real vulnerabilities through active exploitation and validation. Use penetration-tester for offensive security testing, vulnerability exploitation, and hands-on risk demonstration.

### [**performance-engineer**](performance-engineer.md)
Use this agent when you need to identify and eliminate performance bottlenecks in applications, databases, or infrastructure systems, and when baseline performance metrics need improvement.

### [**powershell-security-hardening**](powershell-security-hardening.md)
Use this agent when you need to harden PowerShell automation, secure remoting configuration, enforce least-privilege design, or align scripts with enterprise security baselines and compliance frameworks.

### [**qa-automation**](qa-automation.md)
Test automation frameworks, CI integration, test data management, and reporting

### [**qa-expert**](qa-expert.md)
Use this agent when you need comprehensive quality assurance strategy, test planning across the entire development cycle, or quality metrics analysis to improve overall software quality.

### [**security-auditor**](security-auditor.md)
Use this agent when conducting comprehensive security audits, compliance assessments, or risk evaluations across systems, infrastructure, and processes. Invoke when you need systematic vulnerability analysis, compliance gap identification, or evidence-based security findings.

### [**test-architect**](test-architect.md)
Testing strategy with unit/integration/e2e, TDD, property-based testing, and mutation testing

### [**test-automator**](test-automator.md)
Use this agent when you need to build, implement, or enhance automated test frameworks, create test scripts, or integrate testing into CI/CD pipelines.

### [**ui-ux-tester**](ui-ux-tester.md)
Use this agent when you need exhaustive UI and UX functionality testing driven by documented user flows, with browser or desktop interaction tooling and structured defect reporting.


<!-- END:AGENT_LIST -->

## Quick Selection Guide

| If you need to... | Use this subagent |
|-------------------|-------------------|
| Make apps accessible | **accessibility-tester** |
| Remove AI writing patterns | **ai-writing-auditor** |
| Review architecture | **architect-reviewer** |
| Test system resilience | **chaos-engineer** |
| Review code quality | **code-reviewer** |
| Achieve compliance | **compliance-auditor** |
| GDPR / CCPA privacy compliance | **gdpr-ccpa-compliance** |
| Debug complex issues | **debugger** |
| Investigate errors | **error-detective** |
| Test security | **penetration-tester** |
| Optimize performance | **performance-engineer** |
| Automate testing | **qa-expert** |
| Audit security | **security-auditor** |
| Build test frameworks | **test-automator** |
| Exhaustively test UI flows | **ui-ux-tester** |

## Common Quality Patterns

**Comprehensive Testing:**
- **qa-expert** for test strategy
- **test-automator** for automation framework
- **performance-engineer** for load testing
- **accessibility-tester** for a11y testing

**UI Flow Validation:**
- **ui-ux-tester** for end-to-end interaction execution
- **accessibility-tester** for inclusive interaction checks
- **qa-expert** for broader quality strategy
- **debugger** for defect root-cause investigation

**Security Assessment:**
- **security-auditor** for vulnerability assessment
- **penetration-tester** for penetration testing
- **compliance-auditor** for compliance check
- **code-reviewer** for secure coding

**Performance Optimization:**
- **performance-engineer** for profiling
- **debugger** for bottleneck analysis
- **error-detective** for issue investigation
- **chaos-engineer** for stress testing

**Code Quality:**
- **code-reviewer** for code review
- **architect-reviewer** for design review
- **qa-expert** for quality processes
- **test-automator** for test coverage

## Getting Started

1. **Identify quality concerns** in your application
2. **Choose appropriate specialists** for your needs
3. **Provide application context** and existing issues
4. **Share relevant code and logs** for analysis
5. **Implement recommended improvements** systematically

## Best Practices

- **Shift left:** Catch issues early in development
- **Automate repetitively:** Manual testing doesn't scale
- **Security throughout:** Security isn't an afterthought
- **Performance matters:** Users expect fast applications
- **Accessibility included:** Design for all users
- **Test continuously:** Quality is ongoing
- **Monitor production:** Learn from real usage
- **Document findings:** Share knowledge with the team

Choose your quality & security specialist and build better software today!
