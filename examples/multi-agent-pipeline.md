# Example: Multi-Agent Pipeline

Chain multiple named agents from this catalog together to build, review, and
deploy a feature — each invoked as a subagent (via Claude Code's Agent/Task
tool) with a narrow, self-contained brief, rather than one session
context-switching through every role itself.

## Architecture

```
[business-analyst] --> [payment-integration] --> [code-reviewer] --> [deployment-engineer]
       |                        |                       |                    |
  Breaks down the         Implements the          Reviews the           Deploys the
  feature into tasks      Stripe integration       changes               feature safely
```

Each agent is a real file in this repo (`agents/08-business-product/business-analyst.md`,
`agents/07-specialized-domains/payment-integration.md`,
`agents/04-quality-security/code-reviewer.md`,
`agents/03-infrastructure/deployment-engineer.md`) — delegate to it by name,
give it a self-contained brief (per `context-manager`'s guidance: pass what's
expensive to re-derive, not a replay of the whole conversation), and let it
report back before moving to the next stage.

## Step 1: business-analyst — break down the feature

```
Delegate to business-analyst: "Break down this feature request into
implementable tasks with acceptance criteria: 'Add Stripe subscription
billing with usage-based pricing.' Trace each task back to the actual
business requirement it satisfies."
```

Expected output:
1. Database schema: `subscriptions`, `usage_records`, `invoices` tables.
2. Stripe integration: webhook handler, checkout session, customer portal.
3. Usage tracking: metered event ingestion, aggregation, billing period rollup.
4. API endpoints: subscription CRUD, usage reporting, invoice history.
5. UI: pricing page, billing settings, usage dashboard.

## Step 2: payment-integration — implement the Stripe integration

```
Delegate to payment-integration: "Implement tasks 1-3 from the attached
billing plan [paste the plan]. Follow existing patterns in the codebase for
the repository, service, and API layers. Use hosted fields/tokenization —
never let raw card data touch our servers."
```

Following `payment-integration`'s own guidance, expect it to:
- Create migration files for the new tables.
- Implement `SubscriptionRepository`, `UsageRepository`, `InvoiceRepository`.
- Create a `BillingService` using Stripe's hosted checkout/tokenization.
- Add a webhook handler with signature verification and an idempotency key
  on every charge-creation call.
- Write unit tests for the service layer.
- Commit each logical unit separately with descriptive messages.

## Step 3: code-reviewer — review with a security and correctness lens

```
Delegate to code-reviewer: "Review all changes on this branch against main.
Focus on security, error handling, and Stripe integration correctness —
verify against payment-integration's own checklist (idempotency keys,
webhook signature verification, no raw card data touching our servers)."
```

Expect it to check:
- Webhook signature verification is actually implemented, not assumed.
- Idempotency keys are present on every Stripe charge-creation call.
- Failed payment handling covers retry, grace period, and cancellation.
- No raw Stripe secret keys or card data anywhere in source.
- Database transactions wrap multi-table writes.
- Tests cover webhook replay, duplicate events, and failed charges.

It leaves structured comments and blocks on critical issues before the next
stage proceeds.

## Step 4: deployment-engineer — deploy safely

```
Delegate to deployment-engineer: "Deploy the billing feature to staging.
Run the migration and smoke-test the webhook endpoint. Confirm a rollback
path exists before promoting to production."
```

Expect it to:
- Verify CI passes on the branch.
- Apply database migrations to staging.
- Deploy the application to the staging environment.
- Send a test webhook event and verify the handler responds correctly.
- Monitor error rates and latency for a defined window before promoting.
- Report deployment status with health-check results and a rollback plan.

## Coordination

Each stage reads only what the prior stage actually produced — the plan,
the diff, the review comments — not a replay of the entire conversation
that produced them (see `context-manager` and `multi-agent-coordinator` for
why: a subagent should get a self-contained brief, not everything that
happens to be in context). No stage should proceed past a blocking issue
raised by the previous one — a `code-reviewer` block on a critical finding
means `deployment-engineer` should not run until it's resolved and
re-reviewed.
