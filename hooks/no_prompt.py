#!/usr/bin/env python3
"""In a session that works from an Owner Queue, the owner answers on the queue, never in a prompt that waits for them.

SKILL.md: "Never ask through a blocking prompt (AskUserQuestion)". The desktop app also tells every session to end its
turn with mcp__ccd_turn__wrap_up, with a question and buttons when the next move is the owner's. On 22 December roc-ui's
weekly retrospective did that for steps its queue already asked for, and the owner said: "The blocking question you just
asked here shouldn't be possible; that's what the owner queue is for."

Claude Code runs this as a PreToolUse hook on both tools, with the call as JSON on stdin. It refuses AskUserQuestion, and
wrap_up with anything filled in besides its recap (the app then draws no box), so a question field the app adds or
renames is refused too. Only in a session whose transcript shows the skill's folder: the plugin is installed for
every session, and a project with no queue keeps the app's box. Anything it can't read lets the call through.
"""
import json
import sys

BOX = "mcp__ccd_turn__wrap_up"
# The skill's folder, as a path in the transcript: loading the skill writes "Base directory for this skill: …", and every
# queue.py command names it. Not the skill's name, "owner-queue:owner-queue": every session's list of installed skills
# holds it, and 11 sessions here with no queue matched on it alone (roc-ui's retrospective, 22 December). Windows paths
# are written with escaped backslashes in JSON.
MARKS = (b"skills/owner-queue", b"skills\\\\owner-queue")
CHUNK = 1 << 20
TO_QUEUE = ("Put the question on this session's Owner Queue (`queue.py ask`) with a recommendation, unless it's there "
            "already, and carry on with that default or with other work.")
REASONS = {
    "AskUserQuestion": "owner-queue: never ask through a prompt that waits for the owner (SKILL.md). " + TO_QUEUE,
    BOX: ("owner-queue: the owner answers on the Owner Queue, never in the app's next-step box (the owner, 22 December: "
          "\"The blocking question you just asked here shouldn't be possible; that's what the owner queue is for\"). "
          + TO_QUEUE + " Then send wrap_up again with its recap alone, and don't ask it in your closing message either. "
          "Refused: "),
}


def works_from_a_queue(transcript):
    """Whether the transcript mentions the skill, read a chunk at a time: a long session's runs to tens of megabytes."""
    keep = max(map(len, MARKS)) - 1
    tail = b""
    with open(transcript, "rb") as f:
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                return False
            seen = tail + chunk
            if any(m in seen for m in MARKS):
                return True
            tail = seen[-keep:]


def refusal(call):
    tool = call.get("tool_name")
    if tool not in REASONS:
        return None
    reason = REASONS[tool]
    if tool == BOX:
        extra = [k for k, v in (call.get("tool_input") or {}).items() if v and k != "recap"]
        if not extra:
            return None
        reason += ", ".join(extra) + "."
    if not works_from_a_queue(call["transcript_path"]):
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def main():
    try:
        answer = refusal(json.load(sys.stdin))
    except Exception:
        return 0
    if answer:
        print(json.dumps(answer))
    return 0


if __name__ == "__main__":
    sys.exit(main())
