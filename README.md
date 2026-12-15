# Claude Goals

Hand Claude a quarterly goal the way a manager hands a direct report an OKR. Claude sets up a goal canvas, asks for the access and the people it needs, runs experiments, reports status on the cadence you choose, and re-plans when the number doesn't move. You manage outcomes, not tasks.

This repo holds the working prototype built for the Anthropic take-home: a capability prediction, a product proposal and a prototype.

- **Write-up with the 2-minute product video:** https://aligned-by-default.github.io/claude-goals/
- **Live product, real Claude:** https://aligned-by-default.github.io/claude-goals/live/ (needs the access key from the share link). Code and architecture are in [`live/`](live/README.md): goal runner, approvals, Integrity Checker, and a simulated company with a SQLite warehouse.
- **Videos:** [2-minute cut](video/claude-goals-2min.mp4) · [6-minute walkthrough](video/claude-goals-demo.mp4)
- **Scripted prototype:**
  - Demo, from the start: https://aligned-by-default.github.io/claude-goals/not-slack/
  - End of the demo, the goal channel with its filled-in canvas: https://aligned-by-default.github.io/claude-goals/not-slack/#end
  - The Claude Goals app: https://aligned-by-default.github.io/claude-goals/not-slack/#goals
  - **The whole quarter (start here, ~3 min):** https://aligned-by-default.github.io/claude-goals/not-slack/#demo-q2. A VP Eng kicks off six goals in #eng-leadership; the quarter plays back fast, slowing down on values, goal setting, planning, batched approvals, a project running in the Claude app, an unprompted investigation, off-track-and-back, a values refusal, a goal conflict and the scorecard. Keys: → next chapter, ← back, Space pause.
  - Three more goal demos, each ending in Claude Goals: [cloud spend (guardrails)](https://aligned-by-default.github.io/claude-goals/not-slack/#demo-cloud), [CI speed (live chart)](https://aligned-by-default.github.io/claude-goals/not-slack/#demo-ci), [support tickets (CSAT counter-metric)](https://aligned-by-default.github.io/claude-goals/not-slack/#demo-support), or [all three](https://aligned-by-default.github.io/claude-goals/not-slack/#demo-all)
  - One goal, with its full channel conversation: https://aligned-by-default.github.io/claude-goals/not-slack/#goal-soc2 (also `#goal-cloud`, `#goal-ci`, `#goal-support`, `#goal-claims`, `#goal-mobile`, `#goal-purchase`; channels via `#chan-security` etc.)
  - The same page on Claude, with live Claude replies: https://claude.ai/artifact/W86iLD4MW6wnZNLzXcoDA5. Source: [`not-slack/index.html`](not-slack/index.html)
- **Write-up (capability prediction, proposal, prototype links):** https://aligned-by-default.github.io/claude-goals/ (source: [`index.html`](index.html))
- **Technical design for an MVP:** [docs/architecture.md](docs/architecture.md)
- **Demo script:** [docs/demo-script.md](docs/demo-script.md)
- **Presentation deck (with speaker notes):** https://claude.ai/artifact/1QbCQQvoyuvpYDGFHtcLA9 (source in `docs/deck/`)

## Run it

It's one self-contained HTML file with no build step and no dependencies.

```bash
git clone https://github.com/aligned-by-default/claude-goals.git && cd claude-goals
python3 -m http.server 8000   # then open http://localhost:8000/not-slack/
```

Or open `not-slack/index.html` directly in a browser. State is kept in the browser's `localStorage`; **Reset demo** in the Demo guide starts the story over.

## What to try

The prototype shows Claude Goals where people already work: a Slack-style workspace (not the real Slack app) for Fernway Insurance, a fictional company.

1. Enter your name, create a channel and add Claude (channel name → Integrations → Add apps and agents).
2. Write: "@Claude we think the purchase flow is too high friction… improve conversion rate by 15%." Claude creates a goal canvas that opens beside the channel for everyone. The editable goal template is at its bottom.
3. Change status updates from daily to weekly in the template. Claude asks for production-at-10%, staging and data-lake access and for Legal and Design; invite them and grant access, limited to `event_log`.
4. Claude works in threads: a funnel analysis with two drop-off points, a walkthrough with screens, a first experiment reviewed by Design and Legal, then an A/B test at 10%.
5. **Skip ahead 1 month.** The goal is red after five flat experiments. Ask about pricing and affordability, and Claude re-plans.
6. **Manage goals in Claude →** at the top of the canvas opens the Goals view (Goals sits above Projects), with status, metrics over the quarter and pending questions.

The **Demo guide** (bottom left) tracks the steps, can insert each message for you, and has **Autoplay** for a hands-free run. Claude's replies are scripted so the demo is repeatable; off-script @Claude messages call Claude live through the `sample` capability when opened on claude.ai.


## What's simulated

Claude's side of the story is scripted so the demo is repeatable: it doesn't run real A/B tests or query a real data lake, and the teammates are simulated. Everything else is a working app: channels, members, threads, canvases (editable, shareable, opened beside the channel for everyone), and the Goals view. Off-script @Claude messages call Claude live through the artifact `sample` capability when the page is opened on claude.ai. [docs/architecture.md](docs/architecture.md) describes the real system.
