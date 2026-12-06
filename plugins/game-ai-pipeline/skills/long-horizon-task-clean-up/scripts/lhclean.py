#!/usr/bin/env python3
"""long-horizon-task clean-up tool.

Finds long-horizon-task state folders (`.long-horizon/` and renamed
`.long-horizon-*/`), classifies each run, archives selected runs into one zip
per run, and restores them. Stdlib only; runs on Windows, macOS and Linux.

An archived folder keeps PROGRESS.md, FINAL.md and DECISIONS.md readable, plus
ARCHIVED.md (the stub this tool reads) and, unless --to moved it elsewhere, the
zip. plan.json goes into the zip, so tools that look for a plan skip the run.

Run `lhclean.py -h` for commands. Scan roots: --root (repeatable), else
$LHC_ROOTS (os.pathsep-separated), else the current folder.
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

ARCHIVE_HOME = os.path.expanduser(os.environ.get("LHC_ARCHIVE_DIR", os.path.join("~", "LongHorizonArchive")))
BATCHES = os.path.join(ARCHIVE_HOME, "batches.jsonl")
DEFAULT_ROOTS = ["."]
SCAN_DEPTH = 14
SKIP_DIRS = {"node_modules", "Library", ".git", "Temp", "Logs", "obj", "Build", "Builds", "dist",
             ".next", "venv", ".venv", "Assets", "Packages", "ProjectSettings", "__pycache__"}
COPY_DIRS = {"trashcan", "_Archive", "_prev", "backup"}
LH_NAME = re.compile(r"^\.long-horizon(-.+)?$")
STUB = "ARCHIVED.md"
KEEP = ("PROGRESS.md", "FINAL.md", "DECISIONS.md")
OPEN_TICKETS = ("pending", "running", "verifying", "blocked", "failed")
LIVE_DAYS = 21
# State files other skills keep at the root of a run that drives long-horizon plans below it.
OWNERS = {"ALIVE.md": "alive-pass", "twin.json": "digital-twin-pipeline",
          "progress.json": "landscape-architect-team"}
CODE_EXT = {".py", ".sh", ".bash", ".zsh", ".js", ".mjs", ".cjs", ".ts", ".cs", ".ps1", ".bat", ".cmd", ".rb"}
TEXT_EXT = CODE_EXT | {".html", ".htm", ".css", ".md", ".json", ".txt", ".yaml", ".yml", ".toml"}
PAGE_EXT = {".html", ".htm", ".css", ".js", ".mjs", ".ts"}
CONFIG_NAMES = {"package.json", "Makefile", "makefile", "Dockerfile", "justfile", "pyproject.toml",
                ".pre-commit-config.yaml"}
JUNK = {".DS_Store", "Thumbs.db", "desktop.ini"}
HOOK_DIRS = {"hooks", ".husky", ".githooks"}
# What long-horizon-task itself writes into a run; anything else there is project material.
STANDARD = {"plan.json", "PROGRESS.md", "DECISIONS.md", "FINAL.md", "profile.md", "tickets", "journal",
            "evidence", "checkpoints", "backup", "ARCHIVED.md"}
IMAGE = re.compile(r"\.(png|jpe?g|webp|gif|svg|mp4|webm)$", re.I)
REF = re.compile(r"[\w./~-]*\.long-horizon(?:-[\w]+)?(?:/[^\s\"'()<>`,;\[\]\\{}|]*)?")
GROUPS = (("live", "Live: unfinished, touched within %dd (keep)" % LIVE_DAYS),
          ("dead", "Dead: unfinished, untouched over %dd" % LIVE_DAYS),
          ("done", "Done"),
          ("copy", "Copies: inside trashcan / backup / _prev / _Archive"),
          ("noplan", "No plan.json"))


# ---------- helpers ----------

def norm(p):
    return os.path.realpath(os.path.expanduser(p))


def roots(arg):
    if arg:
        rs = arg
    elif os.environ.get("LHC_ROOTS"):
        rs = [r for r in os.environ["LHC_ROOTS"].split(os.pathsep) if r]
    else:
        rs = DEFAULT_ROOTS
    rs = [norm(r) for r in rs if os.path.isdir(norm(r))]
    if not rs:
        sys.exit("no scan root exists; pass --root <folder> or set LHC_ROOTS")
    return rs


def walk(root, depth=SCAN_DEPTH):
    """Yield every long-horizon folder below root, without descending into one."""
    base = root.rstrip(os.sep).count(os.sep)
    for dirpath, dirnames, _ in os.walk(root):
        found = [d for d in dirnames if LH_NAME.match(d)]
        for d in found:
            yield os.path.join(dirpath, d)
        if dirpath.count(os.sep) - base >= depth:
            dirnames[:] = []
        else:
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not LH_NAME.match(d)]


def read_json(fp):
    try:
        with open(fp, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def mtime(fp):
    try:
        return os.path.getmtime(fp)
    except OSError:
        return 0


def touched(lh):
    """Newest mtime among the folder's top-level entries (plan.json changes on every update)."""
    best = mtime(lh)
    for name in os.listdir(lh):
        best = max(best, mtime(os.path.join(lh, name)))
    return best


def days_since(ts):
    return int((dt.datetime.now().timestamp() - ts) // 86400) if ts else 9999


def size_of(path, skip=()):
    total = files = 0
    for dirpath, dirnames, filenames in os.walk(path):
        for name in filenames:
            fp = os.path.join(dirpath, name)
            if fp in skip or os.path.islink(fp):
                continue
            try:
                total += os.lstat(fp).st_size
                files += 1
            except OSError:
                pass
    return total, files


def human(n):
    for unit in ("B", "K", "M", "G"):
        if n < 1024 or unit == "G":
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024


def owner_of(project, stop):
    """Nearest ancestor of project (inclusive, stop exclusive) holding another skill's run state."""
    d = project
    while d.startswith(stop + os.sep):
        for marker, skill in OWNERS.items():
            if os.path.exists(os.path.join(d, marker)):
                return d, skill
        d = os.path.dirname(d)
    return None


def root_of(path, rs):
    return next((r for r in rs if path.startswith(r + os.sep)), os.path.dirname(path))


def resolve(arg):
    """A project folder or a long-horizon folder -> the long-horizon folder."""
    p = norm(arg)
    if LH_NAME.match(os.path.basename(p)) and os.path.isdir(p):
        return p
    lh = os.path.join(p, ".long-horizon")
    if os.path.isdir(lh):
        return lh
    sys.exit(f"no long-horizon folder at {arg}")


def read_stub(lh):
    meta = {}
    fp = os.path.join(lh, STUB)
    if os.path.exists(fp):
        with open(fp, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"^- (\w+): (.*)$", line.rstrip("\n"))
                if m:
                    meta[m.group(1)] = m.group(2)
    return meta


# ---------- classification ----------

def describe(lh, rs):
    project = os.path.dirname(lh)
    plan = read_json(os.path.join(lh, "plan.json"))
    tickets = (plan or {}).get("tickets", [])
    live_t = [t for t in tickets if t.get("status") != "dropped"]
    status = (plan or {}).get("status", "-")
    days = days_since(touched(lh))
    parts = set(project.split(os.sep))
    if parts & COPY_DIRS:
        group = "copy"
    elif plan is None:
        group = "noplan"
    elif status == "done":
        group = "done"
    else:
        group = "live" if days <= LIVE_DAYS else "dead"
    owner = owner_of(project, root_of(project, rs))
    size, files = size_of(lh)
    return {"path": lh, "project": project, "group": group, "status": status,
            "done": sum(1 for t in live_t if t.get("status") == "done"), "total": len(live_t),
            "open": sum(1 for t in live_t if t.get("status") in OPEN_TICKETS),
            "days": days, "size": size, "files": files,
            "owner": owner[0] if owner else "", "skill": owner[1] if owner else "",
            "worktree": bool(re.search(r"-wt($|-)", project)), "extra": project_entries(lh),
            "goal": str((plan or {}).get("goal", ""))[:100]}


def scan(rs, refs=True):
    seen, runs = set(), []
    for r in rs:
        for lh in walk(r):
            if lh in seen:
                continue
            seen.add(lh)
            if os.path.exists(os.path.join(lh, STUB)):
                runs.append({"path": lh, "group": "archived", **read_stub(lh)})
            else:
                run = describe(lh, rs)
                if refs:
                    run["refs"] = {k: len(v) for k, v in inbound(lh).items()}
                runs.append(run)
    return runs


def live_siblings(run, rs):
    """Other unarchived, live runs under the same owning run (later rounds may read this one's evidence)."""
    if not run["owner"]:
        return []
    out = []
    for lh in walk(run["owner"]):
        if lh != run["path"] and not os.path.exists(os.path.join(lh, STUB)):
            d = describe(lh, rs)
            if d["group"] == "live":
                out.append(lh)
    return out


def git_tracked(lh):
    try:
        r = subprocess.run(["git", "-C", os.path.dirname(lh), "ls-files", "--", os.path.basename(lh)],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return 0
    return len(r.stdout.splitlines()) if r.returncode == 0 else 0


def git_deleted(lh):
    """Tracked files already missing from disk: an archive commit would sweep them in too."""
    try:
        r = subprocess.run(["git", "-C", os.path.dirname(lh), "ls-files", "--deleted", "--", os.path.basename(lh)],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return 0
    return len(r.stdout.splitlines()) if r.returncode == 0 else 0


def search_root(lh):
    """The git repo holding the run, else the run's project folder."""
    try:
        r = subprocess.run(["git", "-C", os.path.dirname(lh), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, timeout=30)
        if r.returncode == 0 and r.stdout.strip():
            return norm(r.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return os.path.dirname(lh)


_INDEX = {}


def ref_index(root):
    """Every file under root that mentions a long-horizon folder: [(path, kind, refs)], read once per root."""
    if root in _INDEX:
        return _INDEX[root]
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and d not in COPY_DIRS and not LH_NAME.match(d)]
        hook_dir = os.path.basename(dirpath) in HOOK_DIRS
        for name in filenames:
            ext = os.path.splitext(name)[1].lower()
            hook = hook_dir and not ext
            if ext not in TEXT_EXT and name not in CONFIG_NAMES and not hook:
                continue
            fp = os.path.join(dirpath, name)
            try:
                if os.path.getsize(fp) > 5_000_000:
                    continue
                with open(fp, encoding="utf-8", errors="ignore") as f:
                    text = f.read()
            except OSError:
                continue
            if ".long-horizon" not in text or "\0" in text[:1024]:
                continue
            if ext in PAGE_EXT:
                kind = "page"
            elif ext in CODE_EXT or name in CONFIG_NAMES or hook:
                kind = "tool"
            else:
                kind = "doc"
            out.append((fp, kind, set(REF.findall(text))))
    _INDEX[root] = out
    return out


def entry_in(ref, dirpath, root, lh):
    """The path inside lh that ref names, read as given or relative to dirpath or any ancestor up to root."""
    def inside(p):
        p = os.path.normpath(p)
        if p == lh:
            return ""
        if p.startswith(lh + os.sep):
            return os.path.relpath(p, lh).replace(os.sep, "/")
        return None
    if ref.startswith("~"):
        return inside(os.path.expanduser(ref))
    if os.path.isabs(ref):
        hit = inside(ref)
        if hit is not None:
            return hit
        ref = ref.lstrip("/")  # "${ROOT}/.long-horizon/x" leaves "/.long-horizon/x"
    ref = re.sub(r"^[A-Z][A-Z0-9_]*/(?=\.long-horizon)", "", ref)  # "$ROOT/.long-horizon/x" leaves "ROOT/..."
    d = dirpath
    while True:
        hit = inside(os.path.join(d, ref))
        if hit is not None:
            return hit
        if d == root or d == os.path.dirname(d):
            return None
        d = os.path.dirname(d)


def project_entries(lh):
    """Top-level entries long-horizon-task does not create: project files that happen to live in the run."""
    try:
        names = os.listdir(lh)
    except OSError:
        return []
    return sorted(n for n in names if n not in STANDARD and n not in JUNK and not re.match(r"archive-.*\.zip$", n))


def inbound(lh):
    """Files outside the run that point into it, by what breaks when it goes:
    pages (show its images), tools (scripts, hooks, configs using code or project files in it), docs (cite it)."""
    root, lh = search_root(lh), norm(lh)
    hits = {"pages": set(), "tools": set(), "docs": set()}
    for fp, kind, refs in ref_index(root):
        for ref in refs:
            entry = entry_in(ref, os.path.dirname(fp), root, lh)
            if entry is None:
                continue
            first = entry.split("/")[0]
            code = os.path.splitext(entry)[1].lower() in CODE_EXT
            if kind == "page" and IMAGE.search(entry):
                hits["pages"].add(fp)
            elif kind in ("tool", "page") and (code or (first and first not in STANDARD)):
                hits["tools"].add(fp)
            else:
                hits["docs"].add(fp)
    hits["docs"] -= hits["pages"] | hits["tools"]
    return {k: sorted(v) for k, v in hits.items()}


# ---------- commands ----------

def cmd_scan(a):
    rs = roots(a.root)
    runs = scan(rs, refs=not a.no_refs and not a.archived)
    if a.json:
        print(json.dumps(runs, ensure_ascii=False, indent=1))
        return
    home = os.path.expanduser("~")
    short = lambda p: "~" + p[len(home):] if p.startswith(home) else p
    if a.archived:
        arch = [r for r in runs if r["group"] == "archived"]
        for i, r in enumerate(arch, 1):
            print(f"{i}. {short(r['path'])}  archived {r.get('date', '?')}, was {r.get('status', '?')}, "
                  f"zip {r.get('zip_size', '?')} at {short(r.get('zip', '?'))}")
        print("nothing archived" if not arch else "")
        return
    i = 0
    for key, title in GROUPS:
        group = sorted([r for r in runs if r["group"] == key], key=lambda r: -r["size"])
        if not group:
            continue
        print(f"\n## {title} ({len(group)}, {human(sum(r['size'] for r in group))})")
        for r in group:
            i += 1
            flags = []
            if r["skill"]:
                flags.append(f"owned by {r['skill']} at {short(r['owner'])}")
            if r["worktree"]:
                flags.append("git worktree")
            n = r.get("refs", {})
            if n.get("pages"):
                flags.append(f"BLOCKS: {n['pages']} pages show its images")
            if n.get("tools"):
                flags.append(f"BLOCKS: {n['tools']} scripts use it")
            if r["extra"]:
                flags.append("holds project files: " + ", ".join(r["extra"][:4]) + (" ..." if len(r["extra"]) > 4 else ""))
            if n.get("docs"):
                flags.append(f"cited by {n['docs']} files")
            tail = f"  [{'; '.join(flags)}]" if flags else ""
            print(f"{i}. {human(r['size']):>7}  {r['status']:<8} {r['done']}/{r['total']} done, "
                  f"{r['days']}d ago  {short(r['path'])}{tail}")
            if r["goal"]:
                print(f"      {r['goal']}")
    archived = sum(1 for r in runs if r["group"] == "archived")
    print(f"\n{i} unarchived runs, {human(sum(r.get('size', 0) for r in runs if r['group'] != 'archived'))}; "
          f"{archived} already archived")


def remove(path):
    def onerror(func, p, _):
        os.chmod(p, stat.S_IWRITE)  # Windows refuses to delete read-only files
        func(p)
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path, onerror=onerror)
    else:
        try:
            os.remove(path)
        except PermissionError:
            onerror(os.remove, path, None)


def zip_name(run, rs, to):
    date = dt.date.today().isoformat()
    if not to:
        return os.path.join(run["path"], f"archive-{date}.zip")
    rel = os.path.relpath(run["path"], root_of(run["path"], rs))
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", rel).strip("_")
    return os.path.join(norm(to), f"{slug}__{date}.zip")


def archive_one(arg, a, rs):
    lh = resolve(arg)
    if os.path.exists(os.path.join(lh, STUB)):
        print(f"skip {lh}: already archived")
        return False
    run = describe(lh, rs)
    exclude = {e.strip() for e in a.exclude.split(",") if e.strip()}
    trash = {e.strip() for e in a.trash.split(",") if e.strip() and os.path.exists(os.path.join(lh, e.strip()))}
    blockers = []
    if run["group"] == "live":
        blockers.append(f"run is live ({run['status']}, {run['open']} open, touched {run['days']}d ago)")
    sib = live_siblings(run, rs)
    if sib:
        blockers.append(f"{run['skill']} run still has live plans that may read this one: "
                        + ", ".join(os.path.relpath(s, run["owner"]) for s in sib))
    refs, root = inbound(lh), search_root(lh)
    rel = lambda ps: ", ".join(os.path.relpath(p, root) for p in ps[:6]) + (" ..." if len(ps) > 6 else "")
    if refs["pages"]:
        blockers.append(f"{len(refs['pages'])} pages outside the run show its images (move them to an "
                        f"images/ folder beside each page first): {rel(refs['pages'])}")
    if refs["tools"]:
        blockers.append(f"{len(refs['tools'])} scripts/hooks/configs use code or project files kept in the "
                        f"run{' (' + ', '.join(run['extra']) + ')' if run['extra'] else ''}: {rel(refs['tools'])}")
    zp = zip_name(run, rs, None if a.in_place else (a.to or ARCHIVE_HOME))
    dropped = sum(size_of(os.path.join(lh, e))[0] for e in exclude if os.path.exists(os.path.join(lh, e)))
    trashed = sum(size_of(os.path.join(lh, e))[0] for e in trash)
    tracked = git_tracked(lh)
    gone = git_deleted(lh)
    print(f"{lh}\n  {run['group']}, plan {run['status']} {run['done']}/{run['total']}, "
          f"{human(run['size'])} in {run['files']} files")
    print(f"  zip -> {zp}" + (f"  (excluding {', '.join(sorted(exclude))}: {human(dropped)} deleted, not zipped)"
                              if exclude else ""))
    if trash:
        print(f"  to system Trash, not zipped: {', '.join(sorted(trash))} ({human(trashed)})")
    print(f"  keeps {', '.join(k for k in KEEP if os.path.exists(os.path.join(lh, k))) or 'nothing'} + {STUB}")
    if tracked:
        print(f"  git: {tracked} tracked files will show as deleted; commit that in its own repo")
    if gone:
        print(f"  git: {gone} of them were already deleted before this archive; ask before committing those")
    if refs["docs"]:
        print(f"  cited by {len(refs['docs'])} other files (notes, data, scripts writing evidence): "
              + rel(refs["docs"][:3]))
    for b in blockers:
        print(f"  BLOCKED: {b}" + (" (overridden by --force)" if a.force else ""))
    if blockers and not a.force:
        return False
    if a.dry_run:
        return True

    for e in sorted(trash):
        err = to_trash(os.path.join(lh, e))
        if err:
            print(f"  FAILED: could not move {e} to the Trash ({err}); run left as it was")
            return False
    os.makedirs(os.path.dirname(zp), exist_ok=True)
    part = zp + ".part"
    count = 0
    with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for dirpath, dirnames, filenames in os.walk(lh):
            rel_dir = os.path.relpath(dirpath, lh)
            if rel_dir == ".":
                dirnames[:] = [d for d in dirnames if d not in exclude]
                filenames = [f for f in filenames if f not in exclude]
            for name in filenames:
                fp = os.path.join(dirpath, name)
                if fp == part or os.path.islink(fp):
                    continue
                z.write(fp, os.path.relpath(fp, lh).replace(os.sep, "/"))
                count += 1
    with zipfile.ZipFile(part) as z:
        bad = z.testzip()
        if bad or len(z.namelist()) != count:
            remove(part)
            sys.exit(f"zip verification failed ({bad or 'file count'}); nothing deleted")
    os.replace(part, zp)
    zsize = os.path.getsize(zp)

    for name in os.listdir(lh):
        fp = os.path.join(lh, name)
        if name in KEEP or fp == zp:
            continue
        remove(fp)
    stub = [f"# Archived long-horizon run", "",
            "Archived by long-horizon-task-clean-up. Restore with "
            "`lhclean.py restore <this folder>`; the full state (plan.json, tickets, journal, evidence) is in the zip.",
            "",
            f"- date: {dt.date.today().isoformat()}",
            f"- status: {run['status']}",
            f"- tickets: {run['done']}/{run['total']} done",
            f"- goal: {run['goal']}",
            f"- zip: {zp}",
            f"- zip_size: {human(zsize)}",
            f"- original_size: {human(run['size'])}",
            f"- excluded: {', '.join(sorted(exclude)) or 'none'}",
            f"- trashed: {', '.join(sorted(trash)) or 'none'}",
            f"- batch: {a.batch}", ""]
    with open(os.path.join(lh, STUB), "w", encoding="utf-8") as f:
        f.write("\n".join(stub))
    print(f"  archived: {human(run['size'])} -> zip {human(zsize)}")
    log_batch(a.batch, {"path": lh, "zip": zp, "excluded": sorted(exclude), "trashed": sorted(trash)})
    return True


def to_trash(path):
    """Move path to the system Trash / Recycle Bin. Returns an error string, or "" on success."""
    path = os.path.abspath(path)
    try:
        if sys.platform == "darwin":
            esc = path.replace("\\", "\\\\").replace('"', '\\"')
            r = subprocess.run(["osascript", "-e", f'tell application "Finder" to delete (POSIX file "{esc}" as alias)'],
                               capture_output=True, text=True, timeout=600)
        elif os.name == "nt":
            kind = "DeleteDirectory" if os.path.isdir(path) else "DeleteFile"
            ps = ("Add-Type -AssemblyName Microsoft.VisualBasic; "
                  f"[Microsoft.VisualBasic.FileIO.FileSystem]::{kind}($env:LHC_TRASH_PATH, "
                  "'OnlyErrorDialogs', 'SendToRecycleBin')")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                               timeout=600, env={**os.environ, "LHC_TRASH_PATH": path})
        elif shutil.which("gio"):
            r = subprocess.run(["gio", "trash", path], capture_output=True, text=True, timeout=600)
        elif shutil.which("trash-put"):
            r = subprocess.run(["trash-put", path], capture_output=True, text=True, timeout=600)
        else:
            return "no trash tool found (install gio or trash-cli)"
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)
    if r.returncode != 0 or os.path.exists(path):
        return (r.stderr or r.stdout).strip()[:200] or "still present"
    return ""


def log_batch(batch, entry):
    os.makedirs(ARCHIVE_HOME, exist_ok=True)
    with open(BATCHES, "a", encoding="utf-8") as f:
        f.write(json.dumps({"batch": batch, "date": dt.datetime.now().isoformat(timespec="seconds"), **entry},
                           ensure_ascii=False) + "\n")


def read_batches():
    if not os.path.exists(BATCHES):
        return []
    with open(BATCHES, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def cmd_archive(a):
    rs = roots(a.root)
    a.batch, used, k = dt.datetime.now().strftime("%Y%m%d-%H%M%S"), {e["batch"] for e in read_batches()}, 2
    base = a.batch
    while a.batch in used:
        a.batch, k = f"{base}-{k}", k + 1
    ok = [archive_one(p, a, rs) for p in a.paths]
    if a.dry_run:
        print(f"\ndry run: {sum(ok)} of {len(ok)} would be archived")
    elif any(ok):
        print(f"\nbatch {a.batch}: {sum(ok)} archived; undo with `lhclean.py restore --batch {a.batch}`")
    if not all(ok) and not a.dry_run:
        sys.exit(1)


def git(top, *args, **kw):
    return subprocess.run(["git", "-C", top, *args], capture_output=True, text=True, **kw)


def cmd_commit(a):
    """One commit per repo holding exactly what archive removed (the files now in each zip) plus ARCHIVED.md."""
    repos = {}
    for arg in a.paths:
        lh = resolve(arg)
        meta = read_stub(lh)
        if not meta:
            print(f"skip {lh}: not archived")
            continue
        top = search_root(lh)
        if git(top, "rev-parse", "--git-dir").returncode != 0:
            print(f"skip {lh}: not in a git repo")
            continue
        rel_lh = os.path.relpath(lh, top).replace(os.sep, "/")
        with zipfile.ZipFile(meta["zip"]) as z:
            in_zip = {f"{rel_lh}/{n}" for n in z.namelist()}
        deleted = [p for p in git(top, "ls-files", "--deleted", "-z", "--", rel_lh).stdout.split("\0") if p]
        gone = [f"{rel_lh}/{e.strip()}" for key in ("excluded", "trashed")
                for e in meta.get(key, "none").split(",") if e.strip() and e.strip() != "none"]
        mine = lambda p: p in in_zip or any(p == g or p.startswith(g + "/") for g in gone)
        ours = [p for p in deleted if mine(p)]
        earlier = [p for p in deleted if not mine(p)]
        paths = ours + (earlier if a.include_earlier else []) + [f"{rel_lh}/{STUB}"]
        repos.setdefault(top, []).append((rel_lh, paths, earlier))
    failed = False
    for top, items in repos.items():
        paths = [p for _, ps, _ in items for p in ps]
        names = [os.path.dirname(r) or os.path.basename(top) for r, _, _ in items]
        subject = (f"chore: archive long-horizon run {names[0]}" if len(items) == 1
                   else f"chore: archive {len(items)} long-horizon runs")
        body = ("Zipped by long-horizon-task-clean-up. Each run folder keeps PROGRESS/FINAL/DECISIONS\n"
                "and an ARCHIVED.md stub; the zip stays untracked.\n\n" + "\n".join(f"- {r}" for r, _, _ in items))
        msg = "\n\n".join([subject, body] + (["\n".join(a.trailer)] if a.trailer else []))
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8", newline="") as f:
            f.write("\0".join(paths))
            spec = f.name
        try:
            pf = ["--pathspec-from-file=" + spec, "--pathspec-file-nul"]
            r = git(top, "add", "-A", *pf)
            if r.returncode == 0:
                r = git(top, "commit", "-m", msg, *pf)
            if r.returncode != 0:
                git(top, "reset", "-q", *pf)
                failed = True
                print(f"FAIL {top}: {(r.stderr or r.stdout).strip()[:400]}\n  nothing committed; changes left unstaged")
                continue
            head = git(top, "log", "-1", "--format=%h %s").stdout.strip()
            print(f"OK   {top}: {head} ({len(paths)} paths)")
        finally:
            os.remove(spec)
        for r_, _, earlier in items:
            if earlier and not a.include_earlier:
                print(f"     {r_}: left {len(earlier)} files deleted before the archive uncommitted "
                      "(--include-earlier commits them too)")
    if failed:
        sys.exit(1)


def restore_one(lh):
    meta = read_stub(lh)
    if not meta:
        print(f"skip {lh}: not archived")
        return False
    zp = meta.get("zip", "")
    if not os.path.exists(zp):
        print(f"FAILED {lh}: zip not found: {zp}")
        return False
    base = norm(lh)
    with zipfile.ZipFile(zp) as z:
        for name in z.namelist():
            if not norm(os.path.join(lh, name)).startswith(base + os.sep):
                print(f"FAILED {lh}: unsafe path in zip: {name}")
                return False
        z.extractall(lh)
        for info in z.infolist():  # extractall drops permission bits (e.g. executable scripts)
            mode = (info.external_attr >> 16) & 0o777
            if mode and not info.is_dir():
                os.chmod(os.path.join(lh, info.filename), mode)
    remove(os.path.join(lh, STUB))
    if norm(os.path.dirname(zp)) == base:
        remove(zp)
        print(f"restored {lh}; zip removed")
    else:
        print(f"restored {lh}; zip kept at {zp}")
    if meta.get("excluded", "none") != "none":
        print(f"  note: {meta['excluded']} were excluded at archive time and are gone")
    if meta.get("trashed", "none") != "none":
        print(f"  note: {meta['trashed']} went to the system Trash; put it back from there if still needed")
    return True


def cmd_restore(a):
    if a.batch:
        paths = [e["path"] for e in read_batches() if e["batch"] == a.batch]
        if not paths:
            sys.exit(f"no batch {a.batch}; `lhclean.py batches` lists them")
    elif a.path:
        paths = [resolve(a.path)]
    else:
        sys.exit("give a run folder or --batch <id>")
    ok = [restore_one(p) for p in paths]
    if not all(ok):
        sys.exit(1)


def cmd_batches(a):
    groups = {}
    for e in read_batches():
        groups.setdefault(e["batch"], []).append(e)
    for b, es in groups.items():
        left = sum(1 for e in es if os.path.exists(os.path.join(e["path"], STUB)))
        print(f"{b}  {es[0]['date']}  {len(es)} runs, {left} still archived")
    print(f"log: {BATCHES}" if groups else "no batches logged")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="lhclean.py", description="Scan, archive and restore long-horizon runs.")
    ap.add_argument("--root", action="append", help="scan root (repeatable)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("scan", help="list unarchived runs grouped live / dead / done / copy / no plan")
    p.add_argument("--archived", action="store_true", help="list archived runs instead")
    p.add_argument("--no-refs", action="store_true", help="skip the check for files pointing into each run (faster)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_scan)

    p = sub.add_parser("archive", help="zip runs and leave a stub; takes project or .long-horizon folders")
    p.add_argument("paths", nargs="+")
    p.add_argument("--dry-run", action="store_true", help="print the plan, change nothing")
    p.add_argument("--to", default="", help=f"folder for the zips (default {ARCHIVE_HOME}, or $LHC_ARCHIVE_DIR)")
    p.add_argument("--in-place", action="store_true", help="keep each zip inside its run folder (frees little space)")
    p.add_argument("--trash", default="", help="top-level entries to move to the system Trash, not zipped, e.g. checkpoints")
    p.add_argument("--exclude", default="", help="top-level entries to delete without zipping, e.g. checkpoints")
    p.add_argument("--force", action="store_true", help="archive a live run or one whose owner run is live")
    p.set_defaults(fn=cmd_archive)

    p = sub.add_parser("commit", help="commit archived runs: one commit per repo, only what archive removed")
    p.add_argument("paths", nargs="+")
    p.add_argument("--include-earlier", action="store_true",
                   help="also commit files in the run that were deleted before the archive")
    p.add_argument("--trailer", action="append", default=[], help="line appended to the message (repeatable)")
    p.set_defaults(fn=cmd_commit)

    p = sub.add_parser("restore", help="unzip an archived run, or a whole batch, back in place")
    p.add_argument("path", nargs="?")
    p.add_argument("--batch", default="", help="restore every run archived in this batch")
    p.set_defaults(fn=cmd_restore)

    p = sub.add_parser("batches", help="list archive batches (each one can be undone with restore --batch)")
    p.set_defaults(fn=cmd_batches)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
