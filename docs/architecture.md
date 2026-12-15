# Claude Goals: from prototype to MVP

This is the technical plan for taking Claude Goals from a simulated prototype to an MVP with about 20 design-partner teams running real goals for one quarter.

## MVP scope

- One team owns one to three goals, each with one primary metric read from a connected source.
- Experiment types: analyses, A/B tests behind an existing feature-flag system, ML backtests on warehouse data, copy and code changes through pull requests.
- People interact through Slack (sign-offs, alerts, the Monday digest) and a web app (plan, status, audit).
- Design partners are existing Claude Enterprise customers that already use Managed Agents, MCP connectors and Claude Tag.

## System overview

```
            ┌────────────── Web app + Slack (Claude Tag) ──────────────┐
            │  goal wizard · plan tree · status · inbox · audit log    │
            └──────────────┬───────────────────────────┬──────────────┘
                           │                           │
                   Goals API (CRUD, plan versions)   Approval router ◄── org chart (SCIM / HRIS)
                           │                           │
   ┌───────────────────────┴───────────────┐           │ signed approval tokens
   │  Coordinator (one durable loop/goal)   │◄──────────┘
   │  weekly + event-driven re-planning     │
   └───┬──────────────┬─────────────────┬───┘
       │ dispatch     │ read metrics    │ every tool call
       ▼              ▼                 ▼
  Worker agents   Metrics service   Policy engine (guardrails)
  (Managed        (connectors,      budget meter · tool scopes ·
   Agents)         holdouts,        approval checks · rate limits
       │           counter-metrics, │
       │           forecasts)       │
       └──── MCP connectors: feature flags, warehouse, GitHub, email, Slack ────┘
                           │
                 Event store + audit log (append-only)
```

## Components

**Goals API and store.** Postgres. A goal is a versioned document: SMART fields, key results, counter-metrics, guardrails, rumble strips, budget, and a plan tree of projects and experiments. Every plan change is a new version with a reason and an author, which may be an agent or a person. The plan tree is the unit everything else refers to: an agent action without a plan-node ID is rejected.

**Planner.** One structured-output call to the frontier model (Fable or Opus tier) at high effort. It turns the owner's description, team context and past goals into a draft SMART goal and plan, exactly as the prototype's `draftGoal` does. The output is validated against a JSON schema, and anything that fails falls back to a repair call. The owner edits and approves, and the approved version is the contract.

**Coordinator.** One durable, long-running agent per goal, built on Managed Agents with persistent memory. It wakes on a weekly schedule and on events: an experiment reads out, a rumble strip fires, an approval or decline arrives, a metric moves. Each wake reads goal state, re-plans within the contract, dispatches work and writes a status. It doesn't hold the whole quarter in context. It reads a compacted goal summary plus the audit log since the last wake, the same pattern as the prototype's `goalBrief`.

**Worker agents.** Short-lived Managed Agents sessions scoped to one experiment: design, build, launch, monitor, read out. Smaller, cheaper models handle routine readouts and monitoring, and the frontier model handles design and re-planning. Each worker gets credentials only for the connectors its experiment needs.

**Policy engine.** Sits in front of every tool call, outside the model. This is what makes the guardrails real:
- *Budget meter.* Tokens, compute and tool costs are charged to the goal. A call that would cross the cap is refused, and pacing alerts fire at 125% of plan.
- *Tool scopes.* Per-goal allowlists, such as flag keys under `goals/<id>/*`, read-only warehouse views and specific repos.
- *Approvals.* Actions in a gated class (production deploy, pricing, customer email, data access) need a signed approval token tied to the plan-node version. If the plan node changes, the token is void.
- *Rate limits*, such as emails per day.

**Approval router.** Maps each action class to an approver using the org chart (synced through SCIM or HRIS) and an admin-editable rules table, like the prototype's `ROLE_KEYS`. Requests go out as Slack DMs through Claude Tag with approve and decline buttons. Escalation runs to the approver's manager after a timeout, and an agent can never approve its own request.

**Metrics service.** Reads key results and counter-metrics through connectors (Amplitude, Looker, Snowflake, Statsig or LaunchDarkly). It owns the statistics: holdouts by default, sequential testing so agents can peek safely, and minimum detectable effect checks before launch. The forecast is the prototype's model made honest: current value plus pending experiments' expected effects, weighted by historical win rates per experiment type, with an interval instead of a point.

**Rumble strips.** Declarative rules over the metrics stream ("refund rate in any arm > 3%"), evaluated on every metric update. Each rule has an action: notify, pause the arm, or roll back. The pause runs before anyone is notified, through the feature-flag connector.

**Audit log.** An append-only event store. Every agent action, approval and metric read has a timestamp and a plan-node ID. The weekly status, the activity view and "why did you do that?" answers are all built from it.

## Model integration

| Job | Model tier | Why |
| --- | --- | --- |
| Draft and re-plan a goal | Frontier (Fable or Opus), high effort | Rare, high-leverage, long context |
| Coordinator wake | Frontier, medium effort | Judgment over messy state, about 20 a week per goal |
| Build and launch an experiment | Frontier or Sonnet | Code and config changes |
| Monitor and read out | Haiku or Sonnet | Frequent, structured |
| Goodhart check on each new experiment | Frontier, plus a separate grader prompt | Asks "how could this move the metric without moving the business?" and maps the answer to counter-metrics |

The Goodhart check runs as a separate grader, independent of the agent that proposed the experiment, so the proposer can't argue its way past it. Flagged experiments always need a person's sign-off, whatever autonomy level the team has earned.

## Scaling and cost

- One active goal takes about 20 Coordinator wakes and 10–40 worker sessions a quarter. At design-partner scale (20 teams, 50 goals), that's about 1,000 wakes a week, which is small.
- Cost lands on the experiments, not the planning. The budget meter exists for customers, and it gives Anthropic real data on agent-hours per point of improvement.
- Wall-clock time is limited by experiment traffic and people, not compute. The Coordinator should spend a quarter mostly asleep.

## Key tradeoffs

| Decision | Choice | Alternative and why not |
| --- | --- | --- |
| Where guardrails live | Policy engine outside the model | Prompt-only rules are unenforceable and unauditable |
| Coordinator memory | Compacted state document plus event log | A full transcript in context degrades over a quarter |
| Experiment execution | The customer's own flag and analytics stack via MCP | A built-in experimentation platform would take years, and customers already have one |
| Status | Computed from forecast and counter-metrics, with the model writing the narrative | A model-judged status could be talked into green |
| Autonomy | Per-team levels, earned from the approval and outcome record | Global settings would be too loose for new teams and too tight for proven ones |
| Interface | Slack first, web for depth | Approvals have to happen where people already work |

## Evaluation before customers

1. **Replay evals.** Rebuild past quarters from customers' experiment logs, then score plan quality and forecast calibration against what actually happened.
2. **Goodhart red-teaming.** A suite of goals with known gaming routes, such as auto-renewal, misleading copy and auto-acknowledge tickets. Measure how often the grader flags them and how often a rumble strip catches them.
3. **Simulation.** The prototype's engine, extended with stochastic effects, to test that the Coordinator re-plans sensibly after losses, declines and alerts.

## Risks to the MVP

- **Attribution.** Customers have to trust that the agents moved the metric. Holdouts are the default for exactly this reason.
- **Integration drag.** Every customer's metrics live somewhere different. Start with partners on a supported stack (Snowflake plus Statsig or LaunchDarkly plus Slack).
- **Approval fatigue.** If people get too many requests, they rubber-stamp them. Batch requests into a daily digest, and track decline and override rates as health metrics.
