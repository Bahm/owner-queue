"""Fail when shipped files changed between two commits without a new plugin version.

Installations update only when .claude-plugin/plugin.json's version changes, so a
change to what ships that keeps the old version never reaches anyone.

    python3 tests/version_bump.py BASE [HEAD]

BASE may be empty, all zeros (a new branch) or a commit no longer in the history
(a force-push): then HEAD's parent is used, and with no parent there is nothing
to compare.
"""
import json, subprocess, sys

# What sessions load. Tests, the README, the licence and CI files don't ship.
NOT_SHIPPED = ("tests/", ".github/", "README.md", "LICENSE", ".gitignore")
MANIFEST = ".claude-plugin/plugin.json"


def git(*args, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r


def exists(rev):
    return bool(rev) and set(rev) != {"0"} and not git("cat-file", "-e", rev + "^{commit}", check=False).returncode


def version(rev):
    r = git("show", f"{rev}:{MANIFEST}", check=False)
    if r.returncode:
        return None
    return json.loads(r.stdout).get("version")


def key(v):
    return tuple(int(p) if p.isdigit() else p for p in v.split("."))


def check(base, head="HEAD"):
    """Returns (ok, message)."""
    if not exists(base):
        base = head + "~1"
        if not exists(base):
            return True, "No earlier commit to compare with."
    changed = [p for p in git("diff", "--name-only", base, head).stdout.splitlines() if p]
    shipped = [p for p in changed if not p.startswith(NOT_SHIPPED) and p != MANIFEST]
    if not shipped:
        return True, "Nothing that ships changed."
    old, new = version(base), version(head)
    if new is None:
        return False, f"{MANIFEST} has no version at {head}."
    if old is not None and key(new) <= key(old):
        sample = ", ".join(shipped[:5]) + (" …" if len(shipped) > 5 else "")
        return False, (f"Shipped files changed ({sample}) but the version is still {new}"
                       f"{'' if new == old else f', not above {old}'}. Installations get a change only"
                       f" with a new version: raise it in {MANIFEST}.")
    return True, f"Shipped files changed and the version went from {old} to {new}."


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    ok, msg = check(*sys.argv[1:])
    print(msg)
    sys.exit(0 if ok else 1)
