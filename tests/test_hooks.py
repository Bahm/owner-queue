#!/usr/bin/env python3
"""hooks/no_prompt.py and hooks/hooks.json. Run: python3 -m unittest tests/test_hooks.py"""
import importlib.util, json, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "hooks/no_prompt.py"
BOX = "mcp__ccd_turn__wrap_up"
RECAP = {"recap": "The 150-turn stage rule is gone."}
ASK = {"ask": "Have you pasted R26's prompt into a new session?", "actions": [{"label": "Pasted, check it"}, {"label": "Later"}]}


class NoPrompt(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def transcript(self, *lines):
        f = self.tmp / f"t{len(list(self.tmp.iterdir()))}.jsonl"
        f.write_text("".join(json.dumps(l) + "\n" for l in lines), encoding="utf-8")
        return f

    def queue_session(self):
        return self.transcript({"type": "user", "message": "check the queue"},
                               {"type": "tool_use", "input": {"command": "python3 ~/.claude/plugins/cache/owner-queue/owner-queue/2.29.1/skills/owner-queue/scripts/queue.py status"}})

    def run_hook(self, tool, given, transcript, raw=None):
        call = raw if raw is not None else json.dumps({"tool_name": tool, "tool_input": given, "transcript_path": str(transcript),
                                                       "hook_event_name": "PreToolUse"})
        r = subprocess.run([sys.executable, str(HOOK)], input=call, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if r.stdout.strip() else None

    def test_a_question_in_the_box_is_refused_in_a_queue_session(self):
        # roc-ui's weekly retrospective, 22 December: four calls with a question and buttons, for steps its queue had.
        q = self.queue_session()
        reason = self.run_hook(BOX, {**ASK, **RECAP}, q)
        self.assertIn("never in the app's next-step box", reason)
        self.assertIn("Refused: ask, actions.", reason)
        for given in ({"ask": ASK["ask"], **RECAP}, {"actions": [{"action": "commit"}], **RECAP}, {"blocked": True, **RECAP},
                      {"question": "Which one?", **RECAP}):
            self.assertIsNotNone(self.run_hook(BOX, given, q), f"{given}: a field the app adds or renames is refused too")
        self.assertIn("never ask through a prompt", self.run_hook("AskUserQuestion", {"questions": [{"question": "Which?"}]}, q))

    def test_what_passes(self):
        q = self.queue_session()
        self.assertIsNone(self.run_hook(BOX, RECAP, q), "a recap alone draws no box")
        self.assertIsNone(self.run_hook(BOX, {"recap": 'R27 is on the queue: "ask" is refused here.'}, q))
        self.assertIsNone(self.run_hook(BOX, {"ask": "", "actions": [], "blocked": False, **RECAP}, q), "empty fields")
        self.assertIsNone(self.run_hook("mcp__ccd_turn__update_plan", {"items": [{"content": "ask"}]}, q))
        other = self.transcript({"type": "user", "message": "fix the login page"})
        self.assertIsNone(self.run_hook(BOX, {**ASK, **RECAP}, other), "a project with no queue keeps the app's box")
        self.assertIsNone(self.run_hook("AskUserQuestion", {"questions": []}, other))
        # Every session lists the installed skills, this one by name: a scratch session of 30 October with no queue matched.
        listed = self.transcript({"type": "attachment", "attachment": {"type": "skill_listing", "content":
                                  "- owner-queue:owner-queue: Use when the user runs /owner-queue, asks to create, attach to …"}})
        self.assertIsNone(self.run_hook(BOX, {**ASK, **RECAP}, listed), "the skill listed, never used")
        self.assertIsNone(self.run_hook(BOX, {**ASK, **RECAP}, self.tmp / "missing.jsonl"), "an unreadable transcript passes")
        self.assertIsNone(self.run_hook(BOX, None, q, raw="not json"))

    def test_the_skill_is_found_on_windows_and_across_chunks(self):
        spec = importlib.util.spec_from_file_location("no_prompt", HOOK)
        hook = importlib.util.module_from_spec(spec); spec.loader.exec_module(hook)
        windows = self.transcript({"command": r"python C:\Users\a\.claude\plugins\cache\owner-queue\owner-queue\2.30.0\skills\owner-queue\scripts\queue.py status"})
        self.assertTrue(hook.works_from_a_queue(windows))
        hook.CHUNK = 7   # the mark falls across chunk boundaries
        self.assertTrue(hook.works_from_a_queue(self.queue_session()))
        self.assertFalse(hook.works_from_a_queue(self.transcript({"message": "skills/owner-ququeue"})))

    def test_the_plugin_runs_it_on_both_tools(self):
        config = json.loads((ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        self.assertEqual(len(config), 1)
        for tool in ("AskUserQuestion", BOX):
            self.assertTrue(re.fullmatch(config[0]["matcher"], tool))
        handler = config[0]["hooks"][0]
        self.assertEqual(handler["onFailure"], "continue", "a hook that can't start never stops the call")
        self.assertEqual(Path(handler["args"][0].replace("${CLAUDE_PLUGIN_ROOT}", str(ROOT))), HOOK)


if __name__ == "__main__":
    unittest.main()
