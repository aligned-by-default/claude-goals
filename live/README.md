# Claude Goals — live prototype

A working version of Claude Goals. In a Slack-like workspace ("Not Slack"), you give Claude an outcome in `#goals`. Claude turns it into a frozen metric spec, plans projects, asks for access, does the work each week with tools, and reports status back in Slack. The goal machinery and Claude are real. The company (Fernway, a car-insurance startup) and its systems are simulated, and they respond to what Claude does.

- **Landing page:** `/` (needs the invite link). It suggests goals to try and explains what's real and what's simulated.
- **Workspace:** `/app`, the Not Slack client forked from the scripted demo, in live mode.
- **Scripted walkthrough video:** `/demo.mp4`

## Try it

1. Open the invite link, enter a name, and pick a suggested goal (or write your own in `#goals`, mentioning `@Claude`).
2. Claude replies in the goal's thread with a **metric spec**: one number defined by SQL over the warehouse, a target, guardrails and values. The server ran each query to get today's value. Reply in the thread to change the spec, or press **Freeze spec**.
3. Claude investigates and posts a **plan** (2–4 projects) plus a **batched access request** (one row per connector). Approve rows, or decline one with a reason and Claude reworks the plan.
4. Press **Run week**. For each project, Claude reads data, then acts:
   - Every write action passes the **Integrity Checker**, a separate model call.
   - Actions outside the approved access, or high risk, become **approval cards** in the thread.
   - Then the simulated week runs and the frozen metric is measured. Claude posts one status message per goal; status comes from the forecast.
5. Open **Claude Goals**, then a goal, then a project, to see every query and tool call in that project's transcript (the "Claude Project").

## Architecture

```
browser (Not Slack fork, web/app.html)            server/app.py (stdlib HTTP, one process)
  #goals channel  ── POST /api/post ───────────▶   Workspace (per visitor)
  cards/buttons   ── POST /api/action ─────────▶     ├─ goal lifecycle + approvals + status
  poll            ◀─ GET /api/sync?since=v ─────     ├─ job queue + worker thread ── agent.py ── Anthropic API (Haiku 5.5)
  Claude Goals    ◀─ GET /api/project ──────────     └─ sim.World (server/sim.py): SQLite warehouse + action APIs
```

**Goal lifecycle**

`defining → awaiting_freeze → planning → awaiting_access → running → done`

- **Spec.** `propose_metric_spec` is a tool. The server runs every SQL query at the current week before accepting the spec. A query that fails or returns no single number goes back to Claude as a tool error, and Claude fixes it. A target on the wrong side of the baseline is rejected the same way. Freezing hashes the spec (`#d7aa23`); from then on, the server measures the metric, never Claude.
- **Plan.** `propose_plan` holds the projects and access rows. Grants are per connector (`ci`, `product`, `cloud`). The warehouse is read-only and admin-granted.
- **Write gate**, in order:
  1. Integrity Checker. It's a separate low-effort call with a structured `{verdict, reason}` output, plus hard rules such as legal-hold data.
  2. Grant check. No approved grant for the connector, a high-risk tool, or an experiment above 10% traffic means a per-action approval card.
  3. Execute against the simulator.
- **Week runner.** For each running goal, each active project gets one short agent run (at most 10 steps) ending in `finish_run(status, update)`. Then `World.tick()` generates the next week's data from the simulator state, and the server measures the metric and guardrails. Status is green, yellow or red, from a 3-point linear forecast to week 13 plus guardrail breaches. Claude's weekly post is a deterministic template filled from the projects' `finish_run` updates. One message per goal per week keeps Slack quiet.

**Context architecture** (`agent.py`)

- **Static prefix, cached:** 21 tools plus the system prompt, identical across phases and workspaces. Every phase sees the same tool list (so the cache stays warm), and the server enforces which tools each phase may use.
- **Goal brief:** one user message rebuilt per run. It holds the frozen spec, measurements, guardrail status, grants, projects with their last updates and notes, the goal notebook (`remember`), the last 10 human-relevant messages from the Slack thread (steering), and the task.
- **Run loop:** top-level `cache_control` caches the growing prefix, so each step pays only for its new turn. Runs are short and stateless. Durable memory is the goal record, not a long transcript, which keeps cost flat over a 13-week quarter. In testing, about 80% of input tokens were cache reads.

**Simulator** (`sim.py`)

A real SQLite warehouse, regenerated weekly: `ci_runs`, `ci_test_results`, `ci_quality`, `quote_sessions` (8k/week), `experiment_results`, `cloud_costs`, `slo`. Each area has hidden ground truth and traps:

- **CI:** 14 flaky tests with 4 root causes. Each is readable from its failure log and fixed only by naming the right cause. Quarantining loses coverage. Moving e2e to nightly raises post-merge failures.
- **Funnel:** a Safari-mobile saved-card payment bug, a confusing coverage step for multi-vehicle quotes, and price shock in CA and NY. Fixes ship as flagged experiments. Discounts lift conversion but cut premium.
- **Cloud:** $413k/month across 14 resource groups. Free savings exist (dev schedules, the batch window, S3 lifecycle, a VPC endpoint, unattached volumes). Rightsizing the busy quote-api breaks its SLO. One volume is under legal hold. A savings plan is a high-risk commitment.

**Costs and safety:** Haiku 5.5 runs at $0.10/$0.50 per million tokens. A full goal set-up costs about $0.005; one week of 3 projects costs about $0.004. Spend is capped per workspace (`WS_CAP_USD`, default $2) and globally (`GLOBAL_CAP_USD`). The site needs an invite code. Each visitor gets an isolated workspace and simulator.

## Run locally

```bash
python3 -m venv .venv && .venv/bin/pip install anthropic
export ANTHROPIC_API_KEY=...
python3 web/build.py                        # builds web/app.html from web/src/
.venv/bin/python server/app.py --port 8090 --data /tmp/gl-data --invite demo
open "http://127.0.0.1:8090/?invite=demo"
```

- Headless end-to-end run: `tests/drive.py ci 2` (also `funnel` or `cloud`).
- Browser test (Playwright): `tests/ui.js`.

## Deploy

`./deploy.sh` copies the code to the `goals-demo` VM (GCP, us-east4-a, static IP 136.107.220.6) and restarts the `goals` systemd unit, which listens on localhost:8080. Caddy sits in front on ports 80/443. It gets a Let's Encrypt certificate for https://136-107-220-6.sslip.io and redirects plain HTTP to it. The firewall rule `allow-goals-demo-web` opens 80/443 for this VM only.

## What's next for an MVP

- **Real connectors:** GitHub Actions, LaunchDarkly, AWS Cost Explorer and the warehouse via MCP, with scoped OAuth grants that map one-to-one to the access rows.
- **Real Slack app:** Block Kit cards and interactivity, threads, a canvas via the Canvas API.
- **Durable jobs:** a queue with retries (not a thread), a Postgres state store, per-org encryption, and an audit log of every tool call and approval.
- **Runtime:** a stronger model (Opus or Sonnet) for planning and the checker, Haiku for project steps, and evaluation of the checker against a labeled set of gaming attempts.
