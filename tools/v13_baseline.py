"""Opt-in, offline PR-01 diagnostics. Never imports the production engine."""
import argparse
import json
import re
import subprocess
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=30).stdout


def tree(repo, rev):
    result = {}
    for row in git(repo, "ls-tree", "-rz", rev).split(b"\0"):
        if row:
            meta, name = row.split(b"\t", 1)
            result[name.decode("utf-8", "surrogateescape")] = meta
    return result


def inspect(repo, baseline, allowed):
    if not SHA.fullmatch(baseline):
        raise ValueError("invalid baseline")
    before, after = tree(repo, baseline), tree(repo, "HEAD")
    changed = sum(after.get(p) != v for p, v in before.items())
    added = set(after) - set(before)
    unexpected = len(added - set(allowed))
    missing = len(set(allowed) - added)
    dirty = bool(git(repo, "status", "--porcelain", "--untracked-files=no"))
    head = git(repo, "rev-parse", "HEAD").decode().strip()
    return {"baseline": baseline, "head": head, "baseline_entries": len(before),
            "changed_existing": changed, "added": len(added),
            "unexpected_added": unexpected, "missing_expected": missing,
            "tracked_worktree_dirty": dirty,
            "pass": not (changed or unexpected or missing or dirty)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        cfg = json.loads((args.repo / "docs/v13_pr01_baseline.json").read_text(encoding="utf-8"))
        report = inspect(args.repo, cfg["baseline"], cfg["allowed_added"])
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print(json.dumps({"pass": False, "error": "baseline inspection failed"}))
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
