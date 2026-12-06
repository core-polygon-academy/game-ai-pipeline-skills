#!/usr/bin/env python3
"""long-horizon-task state tool.

The master agent is the only writer of plan.json; every mutation goes through
this script so writes are atomic and PROGRESS.md is re-rendered each time.
Subagents only use `journal` and `decide`, which append under a file lock.

Run `lht.py -h` for commands. State lives in <root>/.long-horizon/.
"""
import argparse
import datetime as dt
import json
import os
import statistics
import sys
import tempfile

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

STATE_DIR = ".long-horizon"
POINTS = {"S": 1, "M": 2, "L": 4}
OPEN_STATUSES = ("running", "verifying")
LIVE_PLAN_STATUSES = ("running", "paused", "blocked")
ICON = {"pending": "·", "running": "▶", "verifying": "🔍", "done": "✅",
        "blocked": "⛔", "failed": "❌", "dropped": "—"}


# ---------- basics ----------

def now():
    return dt.datetime.now().astimezone().replace(microsecond=0)


def iso(t):
    return t.isoformat()


def parse(s):
    return dt.datetime.fromisoformat(s)


def die(msg):
    print(f"lht: {msg}", file=sys.stderr)
    sys.exit(1)


def state_dir(root):
    return os.path.join(root, STATE_DIR)


def plan_path(root):
    return os.path.join(state_dir(root), "plan.json")


def load(root):
    p = plan_path(root)
    if not os.path.exists(p):
        die(f"no plan at {p}; run `init` first")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def atomic_write(path, text):
    d = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def save(root, plan):
    atomic_write(plan_path(root), json.dumps(plan, indent=2, ensure_ascii=False) + "\n")
    render(root, plan)


def lock(f):
    """Block until this process holds an exclusive lock on open file f."""
    if fcntl:
        fcntl.flock(f, fcntl.LOCK_EX)
        return
    pos = f.tell()
    f.seek(0)
    while True:
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
            break
        except OSError:
            pass  # LK_LOCK gives up after ~10 s; keep waiting
    f.seek(pos)


def unlock(f):
    if fcntl:
        fcntl.flock(f, fcntl.LOCK_UN)
        return
    f.seek(0)
    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def locked_append(path, text):
    with open(path, "a", encoding="utf-8") as f:
        lock(f)
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
        unlock(f)


def ticket(plan, tid):
    for t in plan["tickets"]:
        if t["id"] == tid:
            return t
    die(f"unknown ticket {tid}")


def log(plan, text):
    plan["log"].append({"at": iso(now()), "text": text})


def split(s):
    return [x.strip() for x in s.split(",") if x.strip()] if s else []


# ---------- time & ETA ----------

def close_interval(t, end):
    if t["intervals"] and t["intervals"][-1][1] is None:
        start = parse(t["intervals"][-1][0])
        t["intervals"][-1][1] = iso(max(end, start))


def active_seconds(t):
    total = 0.0
    for a, b in t["intervals"]:
        end = parse(b) if b else now()
        total += (end - parse(a)).total_seconds()
    return total


def union_seconds(intervals):
    spans = sorted((parse(a), parse(b) if b else now()) for a, b in intervals)
    total, cur_a, cur_b = 0.0, None, None
    for a, b in spans:
        if cur_b is None or a > cur_b:
            if cur_b is not None:
                total += (cur_b - cur_a).total_seconds()
            cur_a, cur_b = a, b
        else:
            cur_b = max(cur_b, b)
    if cur_b is not None:
        total += (cur_b - cur_a).total_seconds()
    return total


def fmt_dur(sec):
    m = round(sec / 60)
    if m < 60:
        return f"{m} min"
    h = sec / 3600
    return f"{h:.1f} h" if h < 10 else f"{round(h)} h"


def fmt_range(lo, hi):
    if hi < 3600:
        a, b = max(1, round(lo / 60)), max(1, round(hi / 60))
        return f"{a} min" if a == b else f"{a}–{b} min"
    a, b = lo / 3600, hi / 3600
    if b < 10:
        a, b = round(a * 2) / 2, round(b * 2) / 2
        a, b = (f"{x:g}" for x in (a, b))
    else:
        a, b = round(a), round(b)
    return f"{a} h" if a == b else f"{a}–{b} h"


def eta(plan):
    """Return (text, remaining_points). Active work time only; pauses excluded."""
    done = [t for t in plan["tickets"] if t["status"] == "done" and t["intervals"]]
    remaining = [t for t in plan["tickets"]
                 if t["status"] in ("pending", "running", "verifying", "blocked")]
    rem_pts = sum(POINTS[t["size"]] for t in remaining)
    if rem_pts == 0:
        return "—", 0
    if len(done) < 3:
        return "calibrating", rem_pts
    rates = sorted(active_seconds(t) / POINTS[t["size"]] for t in done)
    if len(rates) >= 4:
        q = statistics.quantiles(rates, n=4)
        lo_rate, hi_rate = q[0], q[2]
    else:
        lo_rate, hi_rate = rates[0], rates[-1]
    all_iv = [iv for t in plan["tickets"] for iv in t["intervals"]]
    wall = union_seconds(all_iv)
    act = sum(active_seconds(t) for t in plan["tickets"])
    par = 1.0
    if plan["max_parallel"] > 1 and wall > 0:
        par = min(max(act / wall, 1.0), float(plan["max_parallel"]))
    lo, hi = rem_pts * lo_rate / par, rem_pts * hi_rate / par
    # Work in flight is partly done already.
    for t in remaining:
        if t["status"] in OPEN_STATUSES:
            lo -= min(active_seconds(t), POINTS[t["size"]] * lo_rate) / par
            hi -= min(active_seconds(t), POINTS[t["size"]] * hi_rate) / par
    lo, hi = max(lo, 60), max(hi, 60)
    return fmt_range(lo, hi) + " of work", rem_pts


def counts(plan):
    live = [t for t in plan["tickets"] if t["status"] != "dropped"]
    done = sum(1 for t in live if t["status"] == "done")
    return done, len(live)


# ---------- decisions ----------

def decisions_path(root):
    return os.path.join(state_dir(root), "DECISIONS.md")


def decision_counts(root):
    p = decisions_path(root)
    if not os.path.exists(p):
        return 0, 0
    total = high = 0
    with open(p, encoding="utf-8") as f:
        for line in f:
            if line.startswith("- **D "):
                total += 1
                if "impact: high" in line:
                    high += 1
    return total, high


# ---------- render ----------

def header_lines(root, plan):
    d, n = counts(plan)
    e, _ = eta(plan)
    lines = [f"# {plan['project']} — {d}/{n} done · ETA {e}"]
    st = plan["status"]
    if st == "paused":
        st += f" ({plan.get('pause_reason') or 'paused'}"
        st += f", resume after {plan['paused_until']})" if plan.get("paused_until") else ")"
    lines.append(f"Status: {st}")
    finished = [t for t in plan["tickets"] if t["status"] == "done" and t["intervals"]]
    if finished:
        last = max(enumerate(finished), key=lambda it: (it[1]["intervals"][-1][1], it[0]))[1]
        lines.append(f"Last: {last['id']} ✅ {fmt_dur(active_seconds(last))}")
    running = [t["id"] for t in plan["tickets"] if t["status"] in OPEN_STATUSES]
    lines.append("Running: " + (", ".join(running) if running else "—"))
    blocked = [t for t in plan["tickets"] if t["status"] in ("blocked", "failed")]
    lines.append("Blockers: " + ("; ".join(f"{t['id']} ({t['notes'] or t['status']})"
                                          for t in blocked) if blocked else "—"))
    tot, high = decision_counts(root)
    lines.append(f"Decisions: {tot} total, {high} high-impact → DECISIONS.md")
    all_iv = [iv for t in plan["tickets"] for iv in t["intervals"]]
    if all_iv:
        lines.append(f"Active time: {fmt_dur(union_seconds(all_iv))}"
                     + (f" · first ETA: {plan['first_eta']}" if plan.get("first_eta") else ""))
    return lines


def render(root, plan):
    out = header_lines(root, plan)
    out += ["", f"Goal: {plan['goal']}",
            f"Profile: {plan['profile']} · max_parallel: {plan['max_parallel']}", "",
            "| # | Ticket | Size | Status | Took | Notes |",
            "|---|---|---|---|---|---|"]
    for t in plan["tickets"]:
        took = fmt_dur(active_seconds(t)) if t["intervals"] else ""
        title = t["title"] + (" *(added)*" if t.get("added") else "")
        notes = t["notes"].replace("|", "/") if t["notes"] else ""
        if t["attempts"] > 1:
            notes = f"attempt {t['attempts']}" + (f"; {notes}" if notes else "")
        out.append(f"| {t['id']} | {title} | {t['size']} | {ICON[t['status']]} {t['status']} "
                   f"| {took} | {notes} |")
    out += ["", "## Log (newest first)", ""]
    out += [f"- {e['at'][:16].replace('T', ' ')} {e['text']}" for e in reversed(plan["log"])]
    atomic_write(os.path.join(state_dir(root), "PROGRESS.md"), "\n".join(out) + "\n")


def report_line(root, plan, t):
    d, n = counts(plan)
    e, _ = eta(plan)
    line = f"✅ {t['id']} done ({fmt_dur(active_seconds(t))}) · {d}/{n} · ETA {e}"
    blocked = [x["id"] for x in plan["tickets"] if x["status"] in ("blocked", "failed")]
    if blocked:
        line += f" · blocked: {', '.join(blocked)}"
    return line


# ---------- commands ----------

def cmd_init(a):
    sd = state_dir(a.root)
    if os.path.exists(plan_path(a.root)):
        die(f"plan already exists in {sd}")
    for sub in ("", "tickets", "journal", "evidence"):
        os.makedirs(os.path.join(sd, sub), exist_ok=True)
    plan = {"version": 1, "project": a.project, "goal": a.goal, "profile": a.profile,
            "max_parallel": a.max_parallel, "status": "planning", "created": iso(now()),
            "approved_at": None, "paused_until": None, "pause_reason": None,
            "tickets": [], "log": []}
    log(plan, "plan created")
    if not os.path.exists(decisions_path(a.root)):
        atomic_write(decisions_path(a.root),
                     f"# Decisions — {a.project}\n\nJudgment calls the ticket specs did not settle. "
                     "Format: id · ticket · choice · why · alternatives · reversible · impact.\n\n")
    save(a.root, plan)
    print(sd)


def cmd_add(a):
    plan = load(a.root)
    if any(t["id"] == a.id for t in plan["tickets"]):
        die(f"{a.id} already exists")
    if a.size not in POINTS:
        die("size must be S, M or L (split anything bigger)")
    plan["tickets"].append({
        "id": a.id, "title": a.title, "size": a.size, "depends_on": split(a.depends),
        "resources": split(a.resources), "skill": a.skill, "status": "pending",
        "attempts": 0, "added": plan["status"] != "planning", "intervals": [], "notes": ""})
    if plan["status"] != "planning":
        log(plan, f"{a.id} added: {a.title}")
    save(a.root, plan)


def cmd_edit(a):
    plan = load(a.root)
    t = ticket(plan, a.id)
    for field in ("title", "size", "skill"):
        v = getattr(a, field)
        if v is not None:
            t[field] = v
    if a.depends is not None:
        t["depends_on"] = split(a.depends)
    if a.resources is not None:
        t["resources"] = split(a.resources)
    log(plan, f"{a.id} edited")
    save(a.root, plan)


def cmd_set(a):
    plan = load(a.root)
    if a.max_parallel:
        plan["max_parallel"] = a.max_parallel
        log(plan, f"max_parallel → {a.max_parallel}")
    save(a.root, plan)


def cmd_approve(a):
    plan = load(a.root)
    plan["status"] = "running"
    plan["approved_at"] = iso(now())
    log(plan, f"plan approved: {len(plan['tickets'])} tickets")
    save(a.root, plan)


def ready(plan):
    done = {t["id"] for t in plan["tickets"] if t["status"] in ("done", "dropped")}
    open_t = [t for t in plan["tickets"] if t["status"] in OPEN_STATUSES]
    held = {r for t in open_t for r in t["resources"]}
    slots = plan["max_parallel"] - len(open_t)
    out = []
    for t in plan["tickets"]:
        if slots <= 0:
            break
        if t["status"] != "pending" or not set(t["depends_on"]) <= done:
            continue
        if held & set(t["resources"]):
            continue
        out.append(t)
        held |= set(t["resources"])
        slots -= 1
    return out


def cmd_next(a):
    plan = load(a.root)
    if plan["status"] != "running":
        print(json.dumps({"plan_status": plan["status"], "ready": []}))
        return
    print(json.dumps({"plan_status": plan["status"],
                      "ready": [{"id": t["id"], "title": t["title"], "size": t["size"],
                                 "skill": t["skill"]} for t in ready(plan)]}))


def cmd_start(a):
    plan = load(a.root)
    t = ticket(plan, a.id)
    if t["status"] in OPEN_STATUSES:
        die(f"{a.id} is already {t['status']}")
    t["status"] = "running"
    if not a.resume:
        t["attempts"] += 1
    t["intervals"].append([iso(now()), None])
    log(plan, f"{a.id} {'resumed' if a.resume else 'started'} (attempt {t['attempts']})")
    save(a.root, plan)


def cmd_verifying(a):
    plan = load(a.root)
    ticket(plan, a.id)["status"] = "verifying"
    log(plan, f"{a.id} verifying")
    save(a.root, plan)


def finish(a, status, verb):
    plan = load(a.root)
    t = ticket(plan, a.id)
    close_interval(t, now())
    t["status"] = status
    if getattr(a, "reason", None):
        t["notes"] = a.reason
    elif status == "done":
        t["notes"] = ""
    log(plan, f"{a.id} {verb}" + (f": {a.reason}" if getattr(a, "reason", None) else ""))
    save(a.root, plan)
    return plan, t


def cmd_done(a):
    plan, t = finish(a, "done", "done")
    e, _ = eta(plan)
    if not plan.get("first_eta") and e not in ("calibrating", "—"):
        plan["first_eta"] = e
        save(a.root, plan)
    print(report_line(a.root, plan, t))


def cmd_retry(a):
    finish(a, "pending", "sent back for retry")


def cmd_block(a):
    finish(a, "blocked", "blocked")


def cmd_fail(a):
    finish(a, "failed", "failed")


def cmd_unblock(a):
    plan = load(a.root)
    t = ticket(plan, a.id)
    t["status"], t["notes"] = "pending", ""
    log(plan, f"{a.id} unblocked" + (f": {a.reason}" if a.reason else ""))
    save(a.root, plan)


def cmd_drop(a):
    finish(a, "dropped", "dropped")


def last_journal_time(root, tid):
    p = os.path.join(state_dir(root), "journal", f"{tid}.log")
    if not os.path.exists(p):
        return None
    last = None
    with open(p, encoding="utf-8") as f:
        for line in f:
            stamp = line.split(" ", 1)[0]
            try:
                last = parse(stamp)
            except ValueError:
                pass
    return last


def cmd_recover(a):
    """Close the dead interval of an interrupted ticket at its last journal entry."""
    plan = load(a.root)
    t = ticket(plan, a.id)
    if t["status"] not in OPEN_STATUSES:
        die(f"{a.id} is {t['status']}, not interrupted")
    end = last_journal_time(a.root, a.id) or parse(t["intervals"][-1][0])
    close_interval(t, end)
    t["status"] = "pending"
    log(plan, f"{a.id} interrupted; time counted until {iso(end)[11:16]}")
    save(a.root, plan)


def cmd_pause(a):
    plan = load(a.root)
    plan["status"] = "paused"
    plan["pause_reason"] = a.reason
    plan["paused_until"] = a.until
    log(plan, f"paused: {a.reason}" + (f", resume after {a.until}" if a.until else ""))
    save(a.root, plan)


def cmd_run(a):
    plan = load(a.root)
    plan["status"] = "running"
    plan["paused_until"] = plan["pause_reason"] = None
    log(plan, "run resumed")
    save(a.root, plan)


def cmd_halt(a):
    plan = load(a.root)
    plan["status"] = "blocked"
    log(plan, f"halted: {a.reason}")
    save(a.root, plan)


def cmd_finish(a):
    plan = load(a.root)
    plan["status"] = "done"
    log(plan, "project finished → FINAL.md")
    save(a.root, plan)


def cmd_log(a):
    plan = load(a.root)
    log(plan, a.text)
    save(a.root, plan)


def cmd_status(a):
    plan = load(a.root)
    render(a.root, plan)
    print("\n".join(header_lines(a.root, plan)))
    if a.json:
        print(json.dumps({"plan_status": plan["status"],
                          "open": [t["id"] for t in plan["tickets"] if t["status"] in OPEN_STATUSES],
                          "pending": [t["id"] for t in plan["tickets"] if t["status"] == "pending"],
                          "blocked": [t["id"] for t in plan["tickets"]
                                      if t["status"] in ("blocked", "failed")]}))


def cmd_render(a):
    render(a.root, load(a.root))


def cmd_journal(a):
    p = os.path.join(state_dir(a.root), "journal", f"{a.id}.log")
    locked_append(p, f"{iso(now())} {a.text}\n")


def cmd_decide(a):
    p = decisions_path(a.root)
    with open(p, "a+", encoding="utf-8") as f:
        lock(f)
        f.seek(0)
        n = sum(1 for line in f if line.startswith(f"- **D {a.ticket}."))
        entry = (f"- **D {a.ticket}.{n + 1}** · {a.choice} · why: {a.why} · "
                 f"alternatives: {a.alternatives} · reversible: {a.reversible} · "
                 f"impact: {a.impact}\n")
        f.write(entry)
        f.flush()
        os.fsync(f.fileno())
        unlock(f)
    print(f"D {a.ticket}.{n + 1}")


def cmd_hook(a):
    """SessionStart hook: silent unless cwd holds a live long-horizon plan."""
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        data = {}
    root = data.get("cwd") or os.getcwd()
    p = plan_path(root)
    if not os.path.exists(p):
        return
    try:
        with open(p, encoding="utf-8") as f:
            plan = json.load(f)
    except (OSError, json.JSONDecodeError):
        return
    if plan.get("status") not in LIVE_PLAN_STATUSES:
        return
    d, n = counts(plan)
    open_t = [t["id"] for t in plan["tickets"] if t["status"] in OPEN_STATUSES]
    msg = (f"A long-horizon task is in progress in this folder: \"{plan['project']}\", "
           f"{d}/{n} tickets done, plan status {plan['status']}.")
    if open_t:
        msg += f" Ticket(s) {', '.join(open_t)} were in flight when the last session ended."
    msg += (" Tell the user this and ask whether to resume; on yes, invoke the "
            "long-horizon-task skill with `resume`.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                             "additionalContext": msg}}))


def main():
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="lht.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=os.getcwd(), help="project root (default: cwd)")
    sp = ap.add_subparsers(dest="cmd", required=True)

    def sub(name, fn, help_):
        p = sp.add_parser(name, help=help_)
        p.set_defaults(fn=fn)
        return p

    p = sub("init", cmd_init, "create .long-horizon/ and an empty plan")
    p.add_argument("--project", required=True)
    p.add_argument("--goal", required=True)
    p.add_argument("--profile", required=True, help="blender | document | code | local")
    p.add_argument("--max-parallel", type=int, default=1, choices=(1, 2, 3))

    p = sub("add", cmd_add, "register a ticket")
    p.add_argument("id")
    p.add_argument("--title", required=True)
    p.add_argument("--size", required=True)
    p.add_argument("--depends", default="")
    p.add_argument("--resources", default="")
    p.add_argument("--skill", default=None)

    p = sub("edit", cmd_edit, "change ticket fields")
    p.add_argument("id")
    for f in ("title", "size", "skill", "depends", "resources"):
        p.add_argument(f"--{f}", default=None)

    p = sub("set", cmd_set, "change plan settings")
    p.add_argument("--max-parallel", type=int, choices=(1, 2, 3))

    sub("approve", cmd_approve, "user approved the plan; status → running")
    sub("next", cmd_next, "JSON list of tickets ready to start now")

    p = sub("start", cmd_start, "ticket → running")
    p.add_argument("id")
    p.add_argument("--resume", action="store_true", help="continuing after recovery; no new attempt")

    p = sub("verifying", cmd_verifying, "ticket → verifying")
    p.add_argument("id")

    p = sub("done", cmd_done, "ticket verified; prints the progress report line")
    p.add_argument("id")
    for name, fn, h in (("retry", cmd_retry, "ticket failed check; back to pending"),
                        ("block", cmd_block, "ticket needs something it cannot get"),
                        ("fail", cmd_fail, "ticket failed its retry"),
                        ("drop", cmd_drop, "ticket removed from scope")):
        p = sub(name, fn, h)
        p.add_argument("id")
        p.add_argument("--reason", required=True)
    p = sub("unblock", cmd_unblock, "blocked/failed ticket → pending")
    p.add_argument("id")
    p.add_argument("--reason", default="")

    p = sub("recover", cmd_recover, "interrupted ticket: close its timer at last journal entry")
    p.add_argument("id")

    p = sub("pause", cmd_pause, "plan → paused")
    p.add_argument("--reason", required=True)
    p.add_argument("--until", default=None, help="e.g. 15:00")
    sub("run", cmd_run, "plan → running (after pause or halt)")
    p = sub("halt", cmd_halt, "plan → blocked: nothing left can proceed")
    p.add_argument("--reason", required=True)
    sub("finish", cmd_finish, "plan → done")

    p = sub("log", cmd_log, "append a log line")
    p.add_argument("text")
    p = sub("status", cmd_status, "print the progress header (re-renders PROGRESS.md)")
    p.add_argument("--json", action="store_true")
    sub("render", cmd_render, "re-render PROGRESS.md")

    p = sub("journal", cmd_journal, "append a timestamped line to a ticket journal")
    p.add_argument("id")
    p.add_argument("text")

    p = sub("decide", cmd_decide, "append a decision to DECISIONS.md")
    p.add_argument("--ticket", required=True, help="ticket id, or MASTER")
    p.add_argument("--choice", required=True)
    p.add_argument("--why", required=True)
    p.add_argument("--alternatives", required=True)
    p.add_argument("--reversible", required=True, help="yes (how) | no")
    p.add_argument("--impact", required=True, choices=("low", "medium", "high"))

    sub("hook", cmd_hook, "SessionStart hook entry point (reads hook JSON on stdin)")

    a = ap.parse_args()
    a.root = os.path.abspath(a.root)
    a.fn(a)


if __name__ == "__main__":
    main()
