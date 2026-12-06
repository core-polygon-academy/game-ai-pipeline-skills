#!/usr/bin/env python3
"""Project-local trashcan: back up files before an agent modifies or deletes them.

Every snapshot is a byte-exact copy under <project>/trashcan/<UTC-timestamp>_<label>/,
with a manifest (SHA-256 per file, git-tracked flag) and a RESTORE.md carrying the exact
command to undo it. Nothing is ever auto-deleted; use `prune` when you want space back.

    trashcan.py backup .  src/auth.ts src/db.ts --label refactor-auth
    trashcan.py backup .  --git-dirty --label pre-bulk-edit
    trashcan.py rm     .  build/stale.js            # safe delete: copy, then remove
    trashcan.py list   .
    trashcan.py undo   .                            # revert the newest snapshot
    trashcan.py restore-file . src/auth.ts          # newest backup of one file
    trashcan.py find   . auth                       # every backup matching a fragment
    trashcan.py status .
    trashcan.py prune  . --keep 10

Stdlib only. Python 3.8+.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone

TRASH_DIRNAME = "trashcan"

# Skipped when a directory is expanded recursively. Explicitly-named files are
# always backed up, no matter where they live.
SKIP_DIRS = {
    ".git", "node_modules", ".next", "dist", "build", "out", "coverage",
    "vendor", "venv", ".venv", "__pycache__", ".pytest_cache", ".turbo",
    "Library", "Temp", "Obj", "Logs", "Builds", "Il2CppOutputProject",
    "unityLibrary", ".gradle", "Pods", ".dart_tool", "target", ".terraform",
    TRASH_DIRNAME,
}


# ── helpers ──────────────────────────────────────────────────────────────────

def stamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def project_root(start):
    """Nearest enclosing git repo, else the given directory."""
    path = os.path.abspath(start)
    try:
        r = subprocess.run(["git", "-C", path, "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except FileNotFoundError:
        pass
    return path


def is_tracked(root, rel):
    try:
        return subprocess.run(["git", "-C", root, "ls-files", "--error-unmatch", rel],
                              capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


def git_dirty(root):
    """Modified + untracked files, as repo-relative paths."""
    try:
        r = subprocess.run(["git", "-C", root, "status", "--porcelain", "-uall"],
                           capture_output=True, text=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    out = []
    for line in r.stdout.splitlines():
        if len(line) > 3:
            path = line[3:].split(" -> ")[-1].strip().strip('"')
            if os.path.isfile(os.path.join(root, path)):
                out.append(path)
    return out


def expand(root, targets, include_all):
    """Turn files/dirs into a sorted, de-duplicated list of repo-relative file paths."""
    rels, seen = [], set()

    def add(abs_path):
        rel = os.path.relpath(abs_path, root).replace(os.sep, "/")
        if rel not in seen and not rel.startswith(f"{TRASH_DIRNAME}/"):
            seen.add(rel)
            rels.append(rel)

    for t in targets:
        abs_t = t if os.path.isabs(t) else os.path.join(root, t)
        abs_t = os.path.abspath(abs_t)
        if os.path.isfile(abs_t):
            add(abs_t)
        elif os.path.isdir(abs_t):
            for dirpath, dirnames, filenames in os.walk(abs_t):
                if not include_all:
                    dirnames[:] = [d for d in dirnames
                                   if d not in SKIP_DIRS and not d.startswith(".")]
                for fn in filenames:
                    add(os.path.join(dirpath, fn))
        else:
            print(f"warn: not found, skipping: {t}", file=sys.stderr)
    return sorted(rels)


def ensure_scaffold(root):
    """Create trashcan/, its README, and a .gitignore entry. Idempotent."""
    base = os.path.join(root, TRASH_DIRNAME)
    os.makedirs(base, exist_ok=True)

    readme = os.path.join(base, "README.md")
    if not os.path.exists(readme):
        with open(readme, "w", encoding="utf-8") as fh:
            fh.write(
                "# trashcan\n\n"
                "Byte-exact backups taken before an AI agent modified or deleted files in "
                "this project.\nEach subfolder is one snapshot: `files/` holds the copies at "
                "their original paths,\n`manifest.json` records a SHA-256 per file, and "
                "`RESTORE.md` has the command to undo it.\n\n"
                "Nothing here is deleted automatically. Recover with:\n\n"
                "```bash\n"
                f"python3 {os.path.abspath(__file__)} list .\n"
                f"python3 {os.path.abspath(__file__)} undo .\n"
                f"python3 {os.path.abspath(__file__)} restore-file . path/to/file\n"
                "```\n\n"
                "Safe to delete this whole folder once you are confident the changes are good.\n"
            )

    gi = os.path.join(root, ".gitignore")
    entry = f"{TRASH_DIRNAME}/"
    if os.path.exists(gi):
        with open(gi, "r", encoding="utf-8", errors="replace") as fh:
            content = fh.read()
        if entry not in content.split():
            with open(gi, "a", encoding="utf-8") as fh:
                fh.write(("" if content.endswith("\n") or not content else "\n")
                         + f"\n# AI agent file backups\n{entry}\n")
            return True
    return False


def is_safety_snapshot(name):
    """Snapshots auto-taken of state about to be overwritten by a restore/revert.

    They record the *damaged* state, not a known-good one. They exist so a mistaken
    recovery is itself reversible, and must never be picked as "the newest backup" —
    otherwise running revert twice would faithfully restore the breakage.
    """
    return "_pre-restore" in name or "_pre-revert" in name


def snapshots(root, include_safety=True):
    base = os.path.join(root, TRASH_DIRNAME)
    if not os.path.isdir(base):
        return []
    out = []
    for name in sorted(os.listdir(base)):
        if not include_safety and is_safety_snapshot(name):
            continue
        man = os.path.join(base, name, "manifest.json")
        if os.path.isfile(man):
            try:
                with open(man, encoding="utf-8") as fh:
                    out.append((name, json.load(fh)))
            except (OSError, json.JSONDecodeError):
                continue
    return out


def dir_size(path):
    total = 0
    for dirpath, _, filenames in os.walk(path):
        for fn in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, fn))
            except OSError:
                pass
    return total


# ── core: snapshot ───────────────────────────────────────────────────────────

def take_snapshot(root, rels, label, reason, quiet=False):
    """Copy the given repo-relative files into a new snapshot. Returns its path or None."""
    if not rels:
        if not quiet:
            print("nothing to back up", file=sys.stderr)
        return None

    added_ignore = ensure_scaffold(root)
    name = stamp() + (f"_{label}" if label else "")
    snap = os.path.join(root, TRASH_DIRNAME, name)
    # A second snapshot inside the same second would otherwise collide.
    suffix = 1
    while os.path.exists(snap):
        suffix += 1
        snap = os.path.join(root, TRASH_DIRNAME, f"{name}-{suffix}")

    entries = []
    for rel in rels:
        src = os.path.join(root, rel)
        if not os.path.isfile(src):
            continue
        dst = os.path.join(snap, "files", rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        entries.append({"path": rel, "bytes": os.path.getsize(src),
                        "sha256": sha256(src), "git_tracked": is_tracked(root, rel)})

    if not entries:
        shutil.rmtree(snap, ignore_errors=True)
        if not quiet:
            print("nothing to back up", file=sys.stderr)
        return None

    untracked = [e["path"] for e in entries if not e["git_tracked"]]
    manifest = {
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "label": label or "", "reason": reason or "", "project_root": root,
        "file_count": len(entries), "untracked_count": len(untracked),
        "total_bytes": sum(e["bytes"] for e in entries), "files": entries,
    }
    with open(os.path.join(snap, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)

    rel_snap = os.path.relpath(snap, root).replace(os.sep, "/")
    me = os.path.abspath(__file__)
    with open(os.path.join(snap, "RESTORE.md"), "w", encoding="utf-8") as fh:
        fh.write(
            f"# Snapshot {os.path.basename(snap)}\n\n"
            f"{len(entries)} files ({human(manifest['total_bytes'])}) copied "
            f"{manifest['created']}.\n"
            f"{len(untracked)} are **not tracked by git** — for those this is the only copy.\n\n"
            + (f"**Reason:** {reason}\n\n" if reason else "")
            + f"## Restore everything\n\n```bash\npython3 {me} restore . {rel_snap}\n```\n\n"
            f"## Restore one file\n\n```bash\n"
            f"python3 {me} restore . {rel_snap} --only <path>\n```\n\n"
            f"Restoring snapshots the current state first, so it is itself reversible.\n\n"
            f"## Contents\n\n"
            + "".join(f"- `{e['path']}`{'' if e['git_tracked'] else '  ← untracked'}\n"
                      for e in entries))

    if not quiet:
        print(f"Snapshot: {rel_snap}")
        print(f"  {len(entries)} files, {human(manifest['total_bytes'])}")
        print(f"  {len(untracked)} untracked by git (this is their only copy)")
        if added_ignore:
            print(f"  added '{TRASH_DIRNAME}/' to .gitignore")
    return snap


# ── subcommands ──────────────────────────────────────────────────────────────

def cmd_backup(args):
    root = project_root(args.root)
    targets = list(args.paths)
    if args.from_file:
        with open(args.from_file, encoding="utf-8") as fh:
            targets += [ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")]
    rels = expand(root, targets, args.all) if targets else []
    if args.git_dirty:
        rels = sorted(set(rels) | set(git_dirty(root)))
    return 0 if take_snapshot(root, rels, args.label, args.reason) else 1


def cmd_rm(args):
    """Back up, then delete. The point is that deletion stops being irreversible."""
    root = project_root(args.root)
    victims = []
    for t in args.paths:
        abs_t = os.path.abspath(t if os.path.isabs(t) else os.path.join(root, t))
        if not os.path.exists(abs_t):
            print(f"warn: not found: {t}", file=sys.stderr)
            continue
        if os.path.commonpath([abs_t, root]) != root:
            print(f"refusing: outside project root: {t}", file=sys.stderr)
            return 1
        if abs_t == root:
            print("refusing: that is the project root", file=sys.stderr)
            return 1
        if os.path.relpath(abs_t, root).split(os.sep)[0] == TRASH_DIRNAME:
            print(f"refusing: inside {TRASH_DIRNAME}/ — use prune instead", file=sys.stderr)
            return 1
        victims.append(abs_t)

    if not victims:
        return 1
    rels = expand(root, victims, include_all=True)
    snap = take_snapshot(root, rels, args.label or "pre-delete",
                         args.reason or f"deleted: {', '.join(args.paths)}")
    if not snap:
        return 1
    if args.dry_run:
        print(f"\nwould delete {len(victims)} path(s); backup kept")
        return 0
    for abs_t in victims:
        shutil.rmtree(abs_t) if os.path.isdir(abs_t) else os.remove(abs_t)
    print(f"\ndeleted {len(victims)} path(s) — recoverable from "
          f"{os.path.relpath(snap, root)}")
    return 0


def cmd_restore(args):
    root = project_root(args.root)
    snap = args.snapshot
    if not os.path.isabs(snap):
        cand = os.path.join(root, snap)
        snap = cand if os.path.exists(cand) else os.path.join(root, TRASH_DIRNAME, snap)
    snap = os.path.abspath(snap)

    man_path = os.path.join(snap, "manifest.json")
    if not os.path.isfile(man_path):
        print(f"no manifest.json in {snap}", file=sys.stderr)
        return 1
    with open(man_path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    root = manifest.get("project_root", root)

    targets = [e for e in manifest["files"] if not args.only or e["path"] in args.only]
    if not targets:
        print("no matching files in snapshot", file=sys.stderr)
        return 1

    changed, identical, absent = [], [], []
    for e in targets:
        src = os.path.join(snap, "files", e["path"])
        dst = os.path.join(root, e["path"])
        if not os.path.isfile(src):
            print(f"warn: missing from snapshot: {e['path']}", file=sys.stderr)
            continue
        if os.path.isfile(dst):
            (identical if sha256(dst) == e["sha256"] else changed).append(e["path"])
        else:
            absent.append(e["path"])
            changed.append(e["path"])

    overwritten = [p for p in changed if p not in absent]
    if overwritten and not args.no_pre_backup and not args.dry_run:
        take_snapshot(root, overwritten, "pre-restore",
                      f"state replaced by restore of {os.path.basename(snap)}")

    if not args.dry_run:
        for path in changed:
            dst = os.path.join(root, path)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(snap, "files", path), dst)

    verb = "would restore" if args.dry_run else "restored"
    print(f"{verb} {len(changed)} files ({len(absent)} were missing), "
          f"{len(identical)} already identical")
    for p in changed[:40]:
        print(f"  {p}")
    if len(changed) > 40:
        print(f"  … and {len(changed) - 40} more")
    return 0


def newest_backup_per_file(root):
    """{rel_path: (snapshot_name, sha256)} taking the most recent backup of each file."""
    latest = {}
    for name, manifest in snapshots(root, include_safety=False):
        for e in manifest["files"]:
            latest[e["path"]] = (name, e["sha256"])
    return latest


def cmd_undo(args):
    root = project_root(args.root)
    snaps = snapshots(root, include_safety=False)
    if not snaps:
        print("no snapshots to undo", file=sys.stderr)
        return 1
    name, manifest = snaps[-1]
    in_snapshot = {e["path"] for e in manifest["files"]}
    print(f"Undoing {name} — {manifest['file_count']} files, {manifest['created']}"
          + (f"\n  {manifest['reason']}" if manifest.get("reason") else "") + "\n")
    rc = cmd_restore(argparse.Namespace(
        root=root, snapshot=os.path.join(root, TRASH_DIRNAME, name),
        only=[], dry_run=args.dry_run, no_pre_backup=False))

    # Undo is deliberately narrow: it reverses one snapshot. Files damaged before that
    # snapshot was taken live in older ones and are NOT touched here — saying so is the
    # difference between a real recovery and someone walking away still broken.
    stragglers = []
    for rel, (snap_name, digest) in newest_backup_per_file(root).items():
        if rel in in_snapshot:
            continue
        dst = os.path.join(root, rel)
        if os.path.isfile(dst) and sha256(dst) != digest:
            stragglers.append((rel, snap_name))
    if stragglers:
        print(f"\n{len(stragglers)} other backed-up file(s) still differ from their newest "
              f"backup — undo did not touch these:")
        for rel, snap_name in stragglers[:10]:
            print(f"  {rel}  (backup in {snap_name})")
        if len(stragglers) > 10:
            print(f"  … and {len(stragglers) - 10} more")
        print(f"\nTo roll every backed-up file to its newest backup:\n"
              f"  python3 {os.path.abspath(__file__)} revert .")
    return rc


def cmd_revert(args):
    """Restore every file the trashcan knows about to its most recent backup.

    This is what people usually mean by "undo what the agent did" when the damage
    spans several operations, and no single snapshot covers all of it.
    """
    root = project_root(args.root)
    latest = newest_backup_per_file(root)
    if not latest:
        print("no backups to revert to", file=sys.stderr)
        return 1

    by_snapshot, identical, missing = {}, [], []
    for rel, (snap_name, digest) in sorted(latest.items()):
        dst = os.path.join(root, rel)
        if os.path.isfile(dst) and sha256(dst) == digest:
            identical.append(rel)
        else:
            if not os.path.isfile(dst):
                missing.append(rel)
            by_snapshot.setdefault(snap_name, []).append(rel)

    changed = [r for rels in by_snapshot.values() for r in rels]
    if not changed:
        print(f"nothing to revert — all {len(identical)} backed-up files already match "
              f"their newest backup")
        return 0

    print(f"{'Would revert' if args.dry_run else 'Reverting'} {len(changed)} files "
          f"({len(missing)} currently missing), {len(identical)} already match\n")
    for rel in changed[:40]:
        print(f"  {rel}")
    if len(changed) > 40:
        print(f"  … and {len(changed) - 40} more")

    if args.dry_run:
        return 0

    overwritten = [r for r in changed if r not in missing]
    if overwritten and not args.no_pre_backup:
        print()
        take_snapshot(root, overwritten, "pre-revert", "state replaced by revert")

    for snap_name, rels in by_snapshot.items():
        for rel in rels:
            src = os.path.join(root, TRASH_DIRNAME, snap_name, "files", rel)
            dst = os.path.join(root, rel)
            if os.path.isfile(src):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
    print(f"\nreverted {len(changed)} files")
    return 0


def cmd_restore_file(args):
    """Restore one file from the most recent snapshot that contains it."""
    root = project_root(args.root)
    rel = os.path.relpath(os.path.abspath(args.path), root).replace(os.sep, "/")
    hits = [(n, m) for n, m in snapshots(root, include_safety=args.include_safety)
            if any(e["path"] == rel for e in m["files"])]
    if not hits:
        print(f"no backup of {rel}", file=sys.stderr)
        if not args.include_safety and any(
                e["path"] == rel for _, m in snapshots(root) for e in m["files"]):
            print("  (only pre-restore/pre-revert copies exist — those hold replaced "
                  "state, not known-good. Pass --include-safety to use one.)",
                  file=sys.stderr)
        return 1
    if args.version:
        if not 1 <= args.version <= len(hits):
            print(f"version must be 1..{len(hits)} (1 = oldest)", file=sys.stderr)
            return 1
        name = hits[args.version - 1][0]
    else:
        name = hits[-1][0]
    print(f"{len(hits)} backups of {rel}; using {name}\n")
    return cmd_restore(argparse.Namespace(
        root=root, snapshot=os.path.join(root, TRASH_DIRNAME, name),
        only=[rel], dry_run=args.dry_run, no_pre_backup=False))


def cmd_find(args):
    root = project_root(args.root)
    frag = args.fragment.lower()
    rows = []
    for name, manifest in snapshots(root):
        for e in manifest["files"]:
            if frag in e["path"].lower():
                rows.append((e["path"], name, e["bytes"], manifest["created"]))
    if not rows:
        print(f"no backups matching '{args.fragment}'")
        return 1
    by_path = {}
    for path, name, size, created in rows:
        by_path.setdefault(path, []).append((name, size, created))
    for path in sorted(by_path):
        versions = by_path[path]
        print(f"\n{path}  ({len(versions)} backup{'s' if len(versions) > 1 else ''})")
        for i, (name, size, created) in enumerate(versions, 1):
            print(f"  [{i}] {name}  {human(size)}  {created}")
    print(f"\nRestore newest: python3 {os.path.abspath(__file__)} "
          f"restore-file . {sorted(by_path)[0]}")
    return 0


def cmd_list(args):
    root = project_root(args.root)
    snaps = snapshots(root)
    if not snaps:
        print(f"no snapshots in {TRASH_DIRNAME}/")
        return 0
    print(f"{len(snaps)} snapshots in {os.path.join(root, TRASH_DIRNAME)}\n")
    for name, m in snaps:
        print(f"  {name}")
        print(f"    {m['file_count']} files · {human(m.get('total_bytes', 0))} · "
              f"{m.get('untracked_count', 0)} untracked · {m['created']}")
        if m.get("reason"):
            print(f"    {m['reason']}")
    return 0


def cmd_status(args):
    root = project_root(args.root)
    base = os.path.join(root, TRASH_DIRNAME)
    snaps = snapshots(root)
    if not snaps:
        print(f"trashcan: empty ({base})")
        return 0
    size = dir_size(base)
    files = sum(m["file_count"] for _, m in snaps)
    print(f"trashcan: {len(snaps)} snapshots · {files} files · {human(size)}")
    print(f"  location: {base}")
    print(f"  oldest:   {snaps[0][0]}")
    print(f"  newest:   {snaps[-1][0]}")
    if size > 200 * 1024 * 1024:
        print(f"\n  Over 200 MB. Prune once the changes are settled:")
        print(f"  python3 {os.path.abspath(__file__)} prune . --keep 10")
    return 0


def cmd_prune(args):
    root = project_root(args.root)
    snaps = snapshots(root)
    if args.days:
        cutoff = datetime.now(timezone.utc).timestamp() - args.days * 86400
        doomed = [(n, m) for n, m in snaps
                  if datetime.fromisoformat(m["created"]).timestamp() < cutoff]
    else:
        doomed = snaps[:-args.keep] if args.keep > 0 else snaps
    if not doomed:
        print(f"nothing to prune ({len(snaps)} snapshots)")
        return 0
    freed = 0
    for name, m in doomed:
        path = os.path.join(root, TRASH_DIRNAME, name)
        freed += dir_size(path)
        print(f"{'would remove' if args.dry_run else 'removing'} {name} "
              f"({m['file_count']} files)")
        if not args.dry_run:
            shutil.rmtree(path)
    print(f"{'would free' if args.dry_run else 'freed'} {human(freed)} · "
          f"{len(snaps) - len(doomed)} snapshots remain")
    return 0


DESTRUCTIVE_BASH = re.compile(
    r"(^|[;&|]\s*)(rm|mv|truncate|shred)\s|>\s*[^\s|>]|\bsed\s+-i\b|"
    r"\bgit\s+(reset\s+--hard|clean\s+-\w*[fd]|checkout\s+--)\b")


def cmd_hook(args):
    """Read a PreToolUse hook payload on stdin and snapshot whatever it is about to change.

    Dormant unless wired into settings.json — see references/automate-with-hook.md.
    Always exits 0: a backup problem must never block the user's work, so failures are
    reported on stderr and the tool call proceeds.
    """
    try:
        payload = json.load(sys.stdin)
        tool = payload.get("tool_name", "")
        inp = payload.get("tool_input", {}) or {}
        root = project_root(payload.get("cwd") or ".")

        targets = []
        if tool in ("Edit", "Write", "MultiEdit"):
            targets = [inp["file_path"]] if inp.get("file_path") else []
        elif tool == "NotebookEdit":
            targets = [inp["notebook_path"]] if inp.get("notebook_path") else []
        elif tool == "Bash":
            cmd = inp.get("command", "")
            if DESTRUCTIVE_BASH.search(cmd):
                for tok in re.findall(r"[\w./~-]+", cmd):
                    p = os.path.expanduser(tok)
                    p = p if os.path.isabs(p) else os.path.join(root, p)
                    if os.path.exists(p) and os.path.abspath(p) != root:
                        targets.append(p)

        rels = [r for r in expand(root, targets, include_all=True)] if targets else []
        if rels:
            take_snapshot(root, rels, args.label or tool.lower(),
                          f"auto: {tool}", quiet=True)
    except Exception as exc:  # never block the agent over a backup
        print(f"trashcan hook: {exc}", file=sys.stderr)
    return 0


def main():
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_root(p):
        p.add_argument("root", nargs="?", default=".",
                       help="any path inside the project (default: cwd)")

    b = sub.add_parser("backup", help="snapshot files or directories")
    add_root(b)
    b.add_argument("paths", nargs="*", help="files/directories to back up")
    b.add_argument("--git-dirty", action="store_true",
                   help="also include every modified and untracked file")
    b.add_argument("--from-file", help="newline-separated list of paths")
    b.add_argument("--all", action="store_true",
                   help="when expanding directories, include vendor/build/dot dirs too")
    b.add_argument("--label", help="short slug appended to the snapshot name")
    b.add_argument("--reason", help="one line recorded in the manifest and RESTORE.md")
    b.set_defaults(func=cmd_backup)

    d = sub.add_parser("rm", help="back up, then delete (safe replacement for rm)")
    add_root(d)
    d.add_argument("paths", nargs="+")
    d.add_argument("--label")
    d.add_argument("--reason")
    d.add_argument("--dry-run", action="store_true", help="snapshot but do not delete")
    d.set_defaults(func=cmd_rm)

    r = sub.add_parser("restore", help="restore a whole snapshot")
    add_root(r)
    r.add_argument("snapshot", help="snapshot directory or bare name")
    r.add_argument("--only", nargs="*", default=[])
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--no-pre-backup", action="store_true")
    r.set_defaults(func=cmd_restore)

    u = sub.add_parser("undo", help="restore the most recent snapshot")
    add_root(u)
    u.add_argument("--dry-run", action="store_true")
    u.set_defaults(func=cmd_undo)

    rv = sub.add_parser("revert",
                        help="restore every backed-up file to its newest backup")
    add_root(rv)
    rv.add_argument("--dry-run", action="store_true")
    rv.add_argument("--no-pre-backup", action="store_true")
    rv.set_defaults(func=cmd_revert)

    rf = sub.add_parser("restore-file", help="restore one file from its newest backup")
    add_root(rf)
    rf.add_argument("path")
    rf.add_argument("--version", type=int, help="pick a specific version (1 = oldest)")
    rf.add_argument("--dry-run", action="store_true")
    rf.add_argument("--include-safety", action="store_true",
                    help="also consider pre-restore/pre-revert snapshots")
    rf.set_defaults(func=cmd_restore_file)

    f = sub.add_parser("find", help="locate backups by path fragment")
    add_root(f)
    f.add_argument("fragment")
    f.set_defaults(func=cmd_find)

    li = sub.add_parser("list", help="list snapshots")
    add_root(li)
    li.set_defaults(func=cmd_list)

    st = sub.add_parser("status", help="summary and disk usage")
    add_root(st)
    st.set_defaults(func=cmd_status)

    p = sub.add_parser("prune", help="delete old snapshots (never automatic)")
    add_root(p)
    p.add_argument("--keep", type=int, default=10, help="how many newest to keep")
    p.add_argument("--days", type=int, help="instead, drop snapshots older than N days")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_prune)

    hk = sub.add_parser("hook", help="PreToolUse hook entry point (reads JSON on stdin)")
    hk.add_argument("--label")
    hk.set_defaults(func=cmd_hook)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
