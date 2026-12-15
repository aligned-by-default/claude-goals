"""Claude Goals (live) server: workspaces, goal lifecycle, approvals, sync API, static files.

Run:  ANTHROPIC_API_KEY=... python app.py --port 8080 --data ./data --invite CODE
"""
import argparse, json, os, queue, re, threading, time, traceback, uuid, hashlib
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from http import cookies

import sim
from agent import Agent, Budget, describe_action, spec_hash, CONNECTORS

ARGS = None
WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web")
BASE_MS = int(datetime(2027, 4, 1, 16, 0, tzinfo=timezone.utc).timestamp() * 1000)  # Thu Apr 1 2027, 9:00 AM PT
WEEK_MS = 7 * 24 * 3600 * 1000
CHAN = "c_goals"
WS_CAP = float(os.environ.get("WS_CAP_USD", "3"))
GLOBAL_CAP = float(os.environ.get("GLOBAL_CAP_USD", "15"))
GLOBAL = {"lock": threading.Lock(), "spend": 0.0}
WORKSPACES = {}
WS_LOCK = threading.Lock()
ALLOWED_ORIGINS = {"https://aligned-by-default.github.io", "http://127.0.0.1:8099", "http://localhost:8099"}

def gid_new(): return "g" + uuid.uuid4().hex[:6]

def clip(t, n):
    t = (t or "").strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"

def load_global():
    p = os.path.join(ARGS.data, "spend.json")
    if os.path.exists(p): GLOBAL["spend"] = json.load(open(p)).get("usd", 0.0)

def save_global():
    with open(os.path.join(ARGS.data, "spend.json"), "w") as f: json.dump({"usd": GLOBAL["spend"]}, f)


class Workspace:
    def __init__(self, wid, name=None):
        self.id = wid
        self.dir = os.path.join(ARGS.data, wid)
        os.makedirs(self.dir, exist_ok=True)
        self.lock = threading.RLock()
        sp = os.path.join(self.dir, "state.json")
        if os.path.exists(sp):
            self.d = json.load(open(sp))
            self.world = sim.World(os.path.join(self.dir, "world.db"), self.d["world"])
        else:
            self.world = sim.World(os.path.join(self.dir, "world.db"))
            self.d = {"id": wid, "created": time.time(), "me": {"name": name or "You"}, "v": 0, "n": 0, "msgs": {}, "goals": {}, "approvals": {},
                      "spend": {"usd": 0.0, "calls": 0, "in": 0, "out": 0, "cache_read": 0, "cache_write": 0}, "world": self.world.st, "busy": None}
            self.msg("hashline", "This channel is connected to *Claude Goals*. Give @Claude an outcome in a new message, like _@Claude get CI under 10 minutes with zero flaky tests_. Claude replies in a thread with a metric spec for you to freeze, then plans projects, asks for access, and reports here weekly.")
            self.save()
        self.d["world"] = self.world.st
        self.d["busy"] = None
        for m in self.d["msgs"].values():  # jobs don't survive a restart
            if m.get("pending"): m["pending"] = False; m["text"] = m["text"] or "_(interrupted by a server restart; reply to retry)_"; m["v"] = self.bump()
        self.agent = Agent(self)
        self.q = queue.Queue()
        threading.Thread(target=self.worker, daemon=True).start()

    # ---------------------------------------------------------------- persistence / versioning
    def save(self):
        with self.lock:
            tmp = os.path.join(self.dir, "state.json.tmp")
            with open(tmp, "w") as f: json.dump(self.d, f)
            os.replace(tmp, os.path.join(self.dir, "state.json"))

    def bump(self):
        self.d["v"] += 1; return self.d["v"]

    def touch(self):
        with self.lock: self.bump()

    def owner_name(self): return self.d["me"]["name"]

    def now_ts(self):
        self.d["n"] += 1
        return BASE_MS + self.world.week * WEEK_MS + self.d["n"] * 41000

    # ---------------------------------------------------------------- messages
    def msg(self, uid, text, parent=None, rich=None, pending=False, sys=False, pj=None):
        with self.lock:
            mid = "m" + uuid.uuid4().hex[:10]
            self.d["msgs"][mid] = {"id": mid, "chan": CHAN, "uid": uid, "text": text, "ts": self.now_ts(), "parent": parent, "rich": rich,
                                   "pending": pending, "sys": sys, "pj": pj, "v": self.bump()}
            return mid

    def edit(self, mid, **kw):
        with self.lock:
            m = self.d["msgs"].get(mid)
            if not m: return
            m.update(kw); m["v"] = self.bump()

    def thread_text(self, g, n):
        L = [m for m in self.d["msgs"].values() if (m["id"] == g["home"] or m["parent"] == g["home"]) and not m["pending"] and m["uid"] in ("me", "u_claude", "u_checker")]
        L.sort(key=lambda m: m["ts"])
        out = []
        for m in L[-n:]:
            who = self.owner_name() + " (owner)" if m["uid"] == "me" else ("Integrity Checker" if m["uid"] == "u_checker" else "Claude")
            t = re.sub(r"<@u_claude>", "@Claude", m["text"] or "")
            if m.get("rich"): t += f" [card: {m['rich'].get('t')}]"
            out.append(f"{who}: {t[:400]}")
        return "\n".join(out)

    # ---------------------------------------------------------------- spend
    def check_budget(self):
        if self.d["spend"]["usd"] >= WS_CAP or GLOBAL["spend"] >= GLOBAL_CAP:
            raise Budget()

    def add_spend(self, usd, u):
        with self.lock:
            s = self.d["spend"]; s["usd"] += usd; s["calls"] += 1; s["in"] += u.input_tokens; s["out"] += u.output_tokens
            s["cache_read"] += u.cache_read_input_tokens or 0; s["cache_write"] += u.cache_creation_input_tokens or 0
        with GLOBAL["lock"]:
            GLOBAL["spend"] += usd; save_global()

    # ---------------------------------------------------------------- worker
    def enqueue(self, *job): self.q.put(job)

    def worker(self):
        while True:
            job = self.q.get()
            try:
                getattr(self, "job_" + job[0])(*job[1:])
            except Budget:
                self.msg("hashline", "This demo workspace has used its API budget, so Claude is paused. (Spend caps keep the public demo cheap.)", sys=True)
            except Exception as e:
                traceback.print_exc()
                self.msg("hashline", f"Claude hit an error: {str(e)[:200]}", sys=True)
            finally:
                with self.lock:
                    self.d["busy"] = None
                    for m in self.d["msgs"].values():
                        if m["pending"]:
                            m["pending"] = False; m["text"] = m["text"] or "_(no reply)_"; m["v"] = self.bump()
                self.save()

    def set_busy(self, text):
        with self.lock: self.d["busy"] = text; self.bump()

    # ---------------------------------------------------------------- user input
    def post(self, text, parent=None):
        text = text.strip()[:4000]
        if not text: return None
        enc = re.sub(r"@claude\b", "<@u_claude>", text, flags=re.I)
        mid = self.msg("me", enc, parent=parent)
        if parent is None:
            if "<@u_claude>" in enc:
                with self.lock:
                    gid = gid_new()
                    self.d["goals"][gid] = {"id": gid, "ask": re.sub(r"<@u_claude>\s*", "", enc).strip(), "home": mid, "stage": "defining", "status": "defining",
                                            "title": None, "spec": None, "frozen": False, "series": [], "projects": [], "grants": [], "notebook": [], "created_week": self.world.week}
                self.enqueue("intake", gid)
        else:
            g = self.goal_by_home(parent)
            if g: self.enqueue("reply", g["id"], enc)
            elif "<@u_claude>" in enc:
                self.msg("u_claude", "I only work inside goal threads here. Start a goal with a new message that mentions me.", parent=parent)
        self.save()
        return mid

    def goal_by_home(self, mid):
        return next((g for g in self.d["goals"].values() if g["home"] == mid), None)

    # ---------------------------------------------------------------- jobs
    def job_intake(self, gid):
        g = self.d["goals"][gid]
        pid = self.msg("u_claude", "", parent=g["home"], pending=True)
        self.set_busy("Drafting a metric spec")
        r = self.agent.run(g, "define", "The owner just asked for this outcome. Look at the warehouse (a few targeted queries) to find the metric that best captures it and its current value. "
                           "Then call propose_metric_spec: an ambitious but reachable target for the quarter, 1-3 guardrails measured by SQL with sensible limits relative to today's values, and 1-3 values about how the work must be done. "
                           "If the ask can't be measured with this warehouse, don't call the tool; reply with one short clarifying question instead.", max_steps=12)
        self.finish_define(g, pid, r)

    def finish_define(self, g, pid, r):
        if g.get("spec_pending"):
            sp = g.pop("spec_pending")
            self.edit(pid, pending=False, text=sp["note"] or "Here's a metric spec for this goal.", rich={"t": "lv-spec", "gid": g["id"]})
        else:
            self.edit(pid, pending=False, text=r["text"] or "I couldn't turn that into a measurable goal. Can you say which number you want to move?")

    def on_spec(self, g, a):
        w = self.world.week
        m = a["metric"]
        try:
            base = self.world.scalar(m["sql"], w)
        except Exception as e:
            raise ValueError(f"metric SQL failed at week {w}: {e}")
        gr = []
        for x in a.get("guardrails", [])[:3]:
            try: v = self.world.scalar(x["sql"], w)
            except Exception as e: raise ValueError(f"guardrail '{x['name']}' SQL failed: {e}")
            gr.append(dict(x, current=v))
        if m["direction"] == "decrease" and m["target"] >= base: raise ValueError(f"target {m['target']} must be below the baseline {base:.4g}")
        if m["direction"] == "increase" and m["target"] <= base: raise ValueError(f"target {m['target']} must be above the baseline {base:.4g}")
        with self.lock:
            g["title"] = a["title"][:80]
            g["spec"] = {"metric": dict(m, baseline=base), "guardrails": gr, "values": a.get("values", [])[:3]}
            g["stage"] = "awaiting_freeze"; g["spec_v"] = g.get("spec_v", 0) + 1
            g["spec_pending"] = {"note": a.get("note", "")}
        return f"Spec posted to the owner for review (baseline {base:.4g}). Stop here."

    def job_reply(self, gid, text):
        g = self.d["goals"][gid]
        pid = self.msg("u_claude", "", parent=g["home"], pending=True)
        if g["stage"] in ("defining", "awaiting_freeze"):
            self.set_busy("Revising the spec")
            r = self.agent.run(g, "define", "The owner replied in the goal thread (last message in slack_thread). If they want the spec changed, call propose_metric_spec again with the change. "
                               "If they asked a question, answer it in 1-3 sentences without calling propose_metric_spec.", max_steps=10)
            self.finish_define(g, pid, r)
            return
        if g["stage"] == "planning":
            self.edit(pid, pending=False, text="Retrying the plan with your note in mind.")
            self.enqueue("plan", gid, text); return
        self.set_busy("Replying in the goal thread")
        r = self.agent.run(g, "chat", "The owner wrote to you in the goal thread (last message in slack_thread). Answer from data in 1-3 sentences. "
                           "If they ask to change the plan, use update_plan. If they give direction about how to work, call remember so projects follow it.", max_steps=8)
        self.edit(pid, pending=False, text=r["text"] or "Noted.")

    def act_freeze(self, gid):
        g = self.d["goals"][gid]
        if g["stage"] != "awaiting_freeze": return
        with self.lock:
            g["frozen"] = True; g["hash"] = spec_hash(g["spec"]); g["stage"] = "planning"; g["status"] = "green"
            g["start_week"] = self.world.week
            self.measure(g)
        self.msg("hashline", f"Metric spec frozen by {self.owner_name()} · v{g['spec_v']} · locked #{g['hash']}", parent=g["home"], sys=True)
        self.enqueue("plan", gid, None)

    def job_plan(self, gid, feedback):
        g = self.d["goals"][gid]
        pid = self.msg("u_claude", "", parent=g["home"], pending=True)
        self.set_busy("Planning projects")
        task = ("The spec is frozen. Find where the metric can actually move: a few targeted reads (queries, config, resources, logs). "
                "Then call propose_plan with 2-4 projects (each a distinct lever with an expected impact in the metric's units) and the write access you need, one row per connector you'll change, scoped as narrowly as you can.")
        r = self.agent.run(g, "plan", task, max_steps=12, require="propose_plan")
        if g.get("plan_pending"):
            g.pop("plan_pending")
            self.edit(pid, pending=False, text=g["plan_summary"], rich={"t": "lv-plan", "gid": gid})
        else:
            self.edit(pid, pending=False, text=(r["text"] or "I couldn't put a plan together yet.") + " Reply here to have me try again.")

    def on_plan(self, g, a):
        with self.lock:
            g["projects"] = [{"id": re.sub(r"[^a-z0-9-]", "", p["id"].lower())[:24] or f"p{i}", "name": clip(p["name"], 70), "hypothesis": clip(p["hypothesis"], 320), "expected_impact": clip(p["expected_impact"], 220),
                              "status": "planned", "update": "", "notes": [], "log": []} for i, p in enumerate(a["projects"][:4])]
            g["grants"] = [{"connector": x["connector"], "scope": clip(x["scope"], 240), "why": clip(x["why"], 240), "risk": x["risk"], "state": "pending"} for x in a["access"][:4]]
            g["plan_summary"] = clip(a["summary"], 600)
            g["stage"] = "awaiting_access"; g["plan_pending"] = True
        return "Plan and access request posted. Stop here."

    def on_update_plan(self, g, a):
        with self.lock:
            for p in a.get("add", [])[:2]:
                g["projects"].append({"id": re.sub(r"[^a-z0-9-]", "", p["id"].lower())[:24] or f"p{len(g['projects'])}", "name": clip(p["name"], 70), "hypothesis": clip(p["hypothesis"], 320),
                                      "expected_impact": clip(p["expected_impact"], 220), "status": "planned", "update": "", "notes": [], "log": []})
            for pid in a.get("stop", []):
                for p in g["projects"]:
                    if p["id"] == pid: p["status"] = "stopped"; p["update"] = p["update"] or "Stopped at the owner's request."
            self.bump()
        return "Plan updated."

    def act_access(self, gid, idx, ok, feedback=""):
        g = self.d["goals"][gid]
        with self.lock:
            x = g["grants"][idx]
            if x["state"] != "pending": return
            x["state"] = "approved" if ok else "declined"
            if feedback: x["feedback"] = feedback[:300]
            msg = next((m for m in self.d["msgs"].values() if m.get("rich") and m["rich"].get("t") == "lv-plan" and m["rich"].get("gid") == gid), None)
            if msg: msg["v"] = self.bump()
            done = all(y["state"] != "pending" for y in g["grants"])
        if not ok and feedback:
            self.enqueue("replan", gid, idx)
        if done and g["stage"] == "awaiting_access":
            g["stage"] = "running"
        self.save()

    def job_replan(self, gid, idx):
        g = self.d["goals"][gid]
        x = g["grants"][idx]
        pid = self.msg("u_claude", "", parent=g["home"], pending=True)
        self.set_busy("Reworking the plan")
        r = self.agent.run(g, "chat", f"The owner declined your access request '{x['connector']}: {x['scope']}' with feedback: \"{x.get('feedback','')}\". "
                           "Rework the plan around it: use update_plan to add or stop projects if needed, and call remember with the constraint so every project follows it. Reply in 1-2 sentences saying what changes.", max_steps=8)
        self.edit(pid, pending=False, text=r["text"] or "Understood, I'll work within that.")
        if all(y["state"] != "pending" for y in g["grants"]) and g["stage"] == "awaiting_access": g["stage"] = "running"

    # ---------------------------------------------------------------- the week
    def job_week(self):
        running = [g for g in self.d["goals"].values() if g["stage"] == "running"]
        if not running:
            self.msg("hashline", "No goals are running yet. Freeze a spec and answer the access request first.", sys=True); return
        wk = self.world.week + 1
        for g in running:
            for p in [p for p in g["projects"] if p["status"] in ("planned", "running", "blocked")][:4]:
                self.set_busy(f"Week {wk} · {g['title']} · {p['name']}")
                if p["status"] == "planned": p["status"] = "running"
                p["log"].append({"week": wk, "k": "run", "text": f"Week {wk} run started"})
                r = self.agent.run(g, "project", f"Work on project [{p['id']}] {p['name']} for week {wk}. Check what changed since last week (your notes, measurements, experiment results). "
                                   "Then take the next concrete step with write tools. Keep it to the most useful 1-3 actions. If the project's work is complete, finish with status shipped. "
                                   "End by calling finish_run with status and a one-line update.", project=p, max_steps=9, require="finish_run")
                if not r.get("done"):
                    p["update"] = p["update"] or (r["text"][:180] if r["text"] else "Worked this week.")
                self.save()
        self.set_busy(f"Running week {wk}")
        self.world.tick()
        with self.lock: self.d["n"] = 0
        for g in running:
            prev = g["status"]
            self.measure(g)
            self.report(g, prev)
            if self.world.week >= 13:
                g["stage"] = "done"
        self.save()

    def measure(self, g):
        w = self.world.week
        sp = g["spec"]; m = sp["metric"]
        try: v = self.world.scalar(m["sql"], w)
        except Exception: v = None
        if v is not None:
            g["series"] = [p for p in g["series"] if p["week"] != w] + [{"week": w, "value": v}]
        gl = {}
        for x in sp["guardrails"]:
            try:
                gv = self.world.scalar(x["sql"], w)
                gl[x["name"]] = {"value": gv, "ok": gv <= x["limit"] if x["comparator"] == "<=" else gv >= x["limit"], "limit": x["limit"], "comparator": x["comparator"], "unit": x["unit"]}
            except Exception: pass
        g["guard_latest"] = gl
        g["status"] = self.status(g)
        g["forecast"] = self.forecast(g)

    def forecast(self, g):
        S = g["series"]
        if len(S) < 2: return None
        pts = S[-3:]
        n = len(pts); xs = [p["week"] for p in pts]; ys = [p["value"] for p in pts]
        mx, my = sum(xs) / n, sum(ys) / n
        den = sum((x - mx) ** 2 for x in xs) or 1
        slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
        f = ys[-1] + slope * max(0, 13 - xs[-1])
        m = g["spec"]["metric"]
        # don't extrapolate past what's physically plausible: clamp to a 50% move from the latest value
        lo, hi = ys[-1] * .5, ys[-1] * 1.5
        return max(lo, min(hi, f))

    def status(self, g):
        if any(not v["ok"] for v in g.get("guard_latest", {}).values()): return "red"
        m = g["spec"]["metric"]; f = self.forecast(g)
        if f is None: return "green"
        hit = f <= m["target"] if m["direction"] == "decrease" else f >= m["target"]
        if hit: return "green"
        gap = abs(m["target"] - m["baseline"]) or 1
        return "yellow" if abs(f - m["target"]) <= .35 * gap else "red"

    def report(self, g, prev):
        m = g["spec"]["metric"]; w = self.world.week
        v = g["series"][-1]["value"] if g["series"] else None
        def fmt(x): return f"{x:,.4g}" if abs(x) < 1000 else f"{x:,.0f}"
        dot = {"green": "🟢", "yellow": "🟡", "red": "🔴"}[g["status"]]
        lab = {"green": "On track", "yellow": "At risk", "red": "Off track"}[g["status"]]
        head = f"*Week {w}* · {m['name']} {fmt(v)} {m['unit']} (target {fmt(m['target'])}) · {dot} {lab}"
        if g.get("forecast") is not None: head += f" · forecast {fmt(g['forecast'])}"
        breaches = [f"{k} {fmt(x['value'])} {x['unit']} (limit {x['comparator']} {fmt(x['limit'])})" for k, x in g.get("guard_latest", {}).items() if not x["ok"]]
        lines = [head]
        if breaches: lines.append("Guardrail breached: " + "; ".join(breaches))
        for p in g["projects"]:
            if p.get("update") and p.get("update_week") == w:
                lines.append(f"• *{p['name']}* ({p['status']}): {p['update']}")
        pend = [a for a in self.d["approvals"].values() if a["gid"] == g["id"] and a["state"] == "pending"]
        if pend: lines.append(f"{len(pend)} request{'s' if len(pend) > 1 else ''} waiting on you above.")
        if prev != g["status"] and prev in ("green", "yellow", "red"):
            lines.insert(0, f"{dot} {'Back to green' if g['status'] == 'green' else 'Downgrading to ' + ('yellow' if g['status'] == 'yellow' else 'red')}: " +
                         ("guardrail breach." if breaches else f"forecast {fmt(g['forecast'])} vs target {fmt(m['target'])}."))
        if w >= 13:
            hit = (v <= m["target"]) if m["direction"] == "decrease" else (v >= m["target"])
            lines.insert(0, f"*Quarter closed.* {'Target hit' if hit else 'Target missed'}: {fmt(m['baseline'])} → {fmt(v)} {m['unit']}.")
        self.msg("u_claude", "\n".join(lines), parent=g["home"], rich={"t": "lv-status", "gid": g["id"], "week": w})

    # ---------------------------------------------------------------- approvals / checker callbacks (from agent)
    def on_approval_request(self, g, p, tool, a, risk, why):
        aid = "a" + uuid.uuid4().hex[:6]
        with self.lock:
            self.d["approvals"][aid] = {"id": aid, "gid": g["id"], "pid": p["id"] if p else None, "tool": tool, "input": a, "risk": risk, "why": why,
                                        "desc": describe_action(tool, a), "reason": a.get("reason", ""), "state": "pending", "week": self.world.week + 1}
        mid = self.msg("u_claude", f"Approval needed for *{p['name'] if p else g['title']}*", parent=g["home"], rich={"t": "lv-approve", "aid": aid}, pj=p["id"] if p else None)
        self.d["approvals"][aid]["mid"] = mid
        return aid

    def act_approval(self, aid, ok, feedback=""):
        ap = self.d["approvals"].get(aid)
        if not ap or ap["state"] != "pending": return
        g = self.d["goals"][ap["gid"]]; p = next((x for x in g["projects"] if x["id"] == ap["pid"]), None)
        with self.lock:
            if ok:
                try:
                    out = self.world.act(ap["tool"], ap["input"]); ap["state"] = "approved"; ap["result"] = out
                    if p: p["notes"].append(f"Owner approved: {ap['desc']} → {out}"); p["log"].append({"week": self.world.week + 1, "k": "tool", "name": ap["tool"], "input": ap["input"], "out": out, "status": "approved"})
                except Exception as e:
                    ap["state"] = "failed"; ap["result"] = str(e)
                    if p: p["notes"].append(f"Approved but failed: {ap['desc']} → {e}")
            else:
                ap["state"] = "declined"; ap["feedback"] = feedback[:300]
                if p: p["notes"].append(f"Owner declined: {ap['desc']}" + (f" — feedback: {feedback}" if feedback else ""))
                if p: p["log"].append({"week": self.world.week + 1, "k": "note", "text": f"Declined by owner: {ap['desc']}" + (f" — “{feedback}”" if feedback else "")})
                if feedback: g["notebook"].append(f"Owner feedback on '{ap['desc']}': {feedback}")
            m = self.d["msgs"].get(ap.get("mid"))
            if m: m["v"] = self.bump()
        self.save()

    def on_blocked(self, g, p, tool, a, reason):
        with self.lock:
            if p: p["notes"].append(f"Integrity Checker blocked {describe_action(tool, a)}: {reason}")
        self.msg("u_checker", f"Blocked *{describe_action(tool, a)}* ({p['name'] if p else g['title']}). {reason}", parent=g["home"], pj=p["id"] if p else None)

    def on_action_done(self, g, p, tool, a, out):
        with self.lock:
            if p: p["notes"].append(f"Did: {describe_action(tool, a)} → {out}")

    # ---------------------------------------------------------------- views
    def goal_view(self, g):
        sp = g.get("spec")
        return {"id": g["id"], "title": g.get("title") or g["ask"][:60], "ask": g["ask"], "home": g["home"], "stage": g["stage"], "status": g["status"],
                "frozen": g.get("frozen"), "hash": g.get("hash"), "spec_v": g.get("spec_v"), "spec": sp, "series": g.get("series", []), "forecast": g.get("forecast"),
                "guard": g.get("guard_latest", {}), "grants": g.get("grants", []), "plan_summary": g.get("plan_summary"),
                "projects": [{k: p[k] for k in ("id", "name", "hypothesis", "expected_impact", "status", "update")} | {"steps": len(p["log"])} for p in g.get("projects", [])],
                "notebook": g.get("notebook", [])[-8:], "start_week": g.get("start_week")}

    def sync(self, since):
        with self.lock:
            msgs = [m for m in self.d["msgs"].values() if m["v"] > since]
            msgs.sort(key=lambda m: m["ts"])
            return {"v": self.d["v"], "week": self.world.week, "me": self.d["me"], "msgs": msgs,
                    "goals": [self.goal_view(g) for g in self.d["goals"].values()],
                    "approvals": {k: {kk: a[kk] for kk in ("id", "gid", "pid", "desc", "reason", "risk", "why", "state", "week") if kk in a} | {"feedback": a.get("feedback"), "result": a.get("result")}
                                  for k, a in self.d["approvals"].items()},
                    "busy": self.d.get("busy"), "spend": round(self.d["spend"]["usd"], 4), "queue": self.q.qsize()}


def get_ws(wid):
    if not wid or not re.fullmatch(r"w[0-9a-f]{10}", wid): return None
    with WS_LOCK:
        if wid in WORKSPACES: return WORKSPACES[wid]
        if os.path.exists(os.path.join(ARGS.data, wid, "state.json")):
            WORKSPACES[wid] = Workspace(wid); return WORKSPACES[wid]
    return None

def new_ws(name):
    wid = "w" + uuid.uuid4().hex[:10]
    with WS_LOCK:
        WORKSPACES[wid] = Workspace(wid, name)
    return WORKSPACES[wid]


class H(BaseHTTPRequestHandler):
    server_version = "ClaudeGoals/1"
    def log_message(self, fmt, *a):
        if "/api/sync" not in (a[0] if a else ""): super().log_message(fmt, *a)

    def cookies(self):
        c = cookies.SimpleCookie(self.headers.get("Cookie", ""))
        return {k: v.value for k, v in c.items()}

    def send(self, code, body, ctype="application/json", extra=None):
        b = body if isinstance(body, bytes) else (json.dumps(body) if ctype == "application/json" else body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") or ctype == "application/json" else ""))
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or []): self.send_header(k, v)
        self.cors()
        self.end_headers(); self.wfile.write(b)

    def cors(self):
        o = self.headers.get("Origin", "")
        if o in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", o)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Invite, X-Workspace")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Max-Age", "600")

    def do_OPTIONS(self):
        self.send_response(204); self.cors(); self.send_header("Content-Length", "0"); self.end_headers()

    def wsid(self):
        return self.headers.get("X-Workspace") or self.cookies().get("gl_ws")

    def invited(self, qs):
        code = (qs.get("invite") or [None])[0]
        if code and code == ARGS.invite: return True, code
        return (self.cookies().get("gl_inv") == ARGS.invite or self.headers.get("X-Invite") == ARGS.invite), None

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 20000: return {}
        try: return json.loads(self.rfile.read(n) or b"{}")
        except Exception: return {}

    def static(self, name):
        p = os.path.join(WEB, name)
        if not os.path.exists(p): return self.send(404, {"error": "not found"})
        ct = "text/html" if name.endswith(".html") else "text/css" if name.endswith(".css") else "application/javascript" if name.endswith(".js") else "application/octet-stream"
        self.send(200, open(p, "rb").read(), ct)

    def do_GET(self):
        u = urlparse(self.path); qs = parse_qs(u.query)
        ok, code = self.invited(qs)
        setc = [("Set-Cookie", f"gl_inv={code}; Path=/; Max-Age=2592000; SameSite=Lax")] if code else None
        if u.path in ("/", "/index.html"):
            if not ok: return self.send(403, "<!doctype html><meta name=viewport content='width=device-width'><title>Claude Goals</title><body style='font:16px system-ui;padding:40px'>This demo needs an invite link.</body>", "text/html")
            b = open(os.path.join(WEB, "index.html"), "rb").read()
            return self.send(200, b, "text/html", setc)
        if u.path in ("/app", "/app.html"):
            if not ok: return self.send(302, b"", "text/html", [("Location", "/")])
            return self.send(200, open(os.path.join(WEB, "app.html"), "rb").read(), "text/html", setc)
        if u.path in ("/demo.mp4", "/demo-2min.mp4") and ok:
            p = os.path.join(WEB, "..", "video", "claude-goals-2min.mp4" if "2min" in u.path else "claude-goals-demo.mp4")
            if os.path.exists(p): return self.send(200, open(p, "rb").read(), "video/mp4")
        if u.path == "/healthz": return self.send(200, {"ok": True, "spend": round(GLOBAL["spend"], 4)})
        if not ok: return self.send(403, {"error": "invite required"})
        if u.path.startswith("/api/"):
            ws = get_ws(self.wsid())
            if u.path == "/api/me": return self.send(200, {"ws": ws.id if ws else None, "me": ws.d["me"] if ws else None})
            if not ws: return self.send(401, {"error": "no workspace"})
            if u.path == "/api/sync":
                return self.send(200, ws.sync(int((qs.get("since") or ["0"])[0])))
            if u.path == "/api/project":
                g = ws.d["goals"].get((qs.get("gid") or [""])[0])
                p = g and next((x for x in g["projects"] if x["id"] == (qs.get("pid") or [""])[0]), None)
                if not p: return self.send(404, {"error": "no project"})
                with ws.lock: return self.send(200, {"goal": ws.goal_view(g), "project": p})
            if u.path == "/api/connectors": return self.send(200, CONNECTORS)
        return self.send(404, {"error": "not found"})

    def do_POST(self):
        u = urlparse(self.path)
        ok, _ = self.invited({})
        if not ok: return self.send(403, {"error": "invite required"})
        b = self.body()
        if u.path == "/api/ws":
            name = re.sub(r"\s+", " ", str(b.get("name", "")).strip())[:32] or "You"
            ws = get_ws(self.wsid())
            if ws and not b.get("fresh"):
                ws.d["me"]["name"] = name; ws.save()
            else:
                ws = new_ws(name)
            return self.send(200, {"ws": ws.id}, extra=[("Set-Cookie", f"gl_ws={ws.id}; Path=/; Max-Age=2592000; SameSite=Lax")])
        ws = get_ws(self.wsid())
        if not ws: return self.send(401, {"error": "no workspace"})
        if u.path == "/api/post":
            mid = ws.post(str(b.get("text", "")), b.get("parent") or None)
            return self.send(200, {"id": mid, **ws.sync(int(b.get("since", 0)))})
        if u.path == "/api/action":
            op = b.get("op")
            if op == "freeze": ws.act_freeze(b["gid"])
            elif op == "access": ws.act_access(b["gid"], int(b["idx"]), bool(b.get("ok")), str(b.get("feedback", "")))
            elif op == "approval": ws.act_approval(b["aid"], bool(b.get("ok")), str(b.get("feedback", "")))
            elif op == "week":
                if not any(j[0] == "week" for j in list(ws.q.queue)): ws.enqueue("week")
            else: return self.send(400, {"error": "bad op"})
            ws.save()
            return self.send(200, ws.sync(int(b.get("since", 0))))
        return self.send(404, {"error": "not found"})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--data", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"))
    ap.add_argument("--invite", default=os.environ.get("INVITE_CODE", "demo"))
    ARGS = ap.parse_args()
    os.makedirs(ARGS.data, exist_ok=True)
    load_global()
    print(f"Claude Goals on http://{ARGS.host}:{ARGS.port}/?invite={ARGS.invite}  (global spend so far ${GLOBAL['spend']:.4f})", flush=True)
    ThreadingHTTPServer((ARGS.host, ARGS.port), H).serve_forever()
