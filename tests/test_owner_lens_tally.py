"""Offline acceptance checks for the standalone Owner Lens tally CLI."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "examples/owner-lens/owner-lens-tally.py"


class OwnerLensTallyTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.canon = self.root / "lens.md"
        self.canon.write_text("- Original rule.\n", encoding="utf-8")
        self.state = self.root / "state"
        self.env = dict(os.environ, OWNER_LENS_CANON=str(self.canon), OWNER_LENS_STATE_DIR=str(self.state))

    def cli(self, *args, error=None):
        proc = subprocess.run([sys.executable, "-B", SCRIPT, *args], env=self.env,
                              capture_output=True, encoding="utf-8")
        if error is None:
            self.assertEqual(proc.returncode, 0, proc.stderr)
        else:
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(error, proc.stderr)
        return proc.stdout

    def record(self, session, action):
        return json.loads(self.cli("record", "--domain", "arch", "--session", session,
                                   "--miss", "stale_premise", "--action", action))

    def propose(self, *args, line="- Check the premise.", error=None):
        return self.cli("propose", "--miss", "stale_premise", "--new-line", line, *args, error=error)

    def test_promotion_uses_only_distinct_qualifying_sessions(self):
        self.record("alpha", "no_effect")
        self.record("bravo", "no_effect")
        self.record("alpha", "pivot")
        self.record("alpha", "correction")
        self.assertTrue(self.record("alpha", "correction")["deduped"])
        self.assertEqual(json.loads(self.cli("status"))["candidates"], {})
        self.propose(error="distinct qualifying sessions")
        self.assertEqual(self.record("bravo", "correction")["status"], "CANDIDATE_READY")
        self.propose()
        self.cli("apply")
        self.assertEqual(json.loads(self.cli("status"))["candidates"], {})

    def test_false_positives_qualify_for_pruning_only(self):
        self.record("alpha", "false_positive")
        self.record("bravo", "pivot")
        self.propose(error="distinct qualifying sessions")
        self.assertEqual(self.record("bravo", "false_positive")["status"], "PRUNE_CANDIDATE_READY")
        status = json.loads(self.cli("status"))
        self.assertEqual(status["candidates"], {})
        self.assertEqual(status["prune_candidates"], {"stale_premise": ["alpha", "bravo"]})
        # False positives cannot qualify an append, only a replace/prune.
        self.propose(error="distinct qualifying sessions for append")
        self.propose("--replace-line", "- Original rule.")
        # Tampering the pending operation back to append must also fail at apply.
        pjson = self.state / "pending.json"
        proposal = json.loads(pjson.read_text(encoding="utf-8"))
        proposal["operation"] = "append"
        pjson.write_text(json.dumps(proposal), encoding="utf-8")
        self.cli("apply", error="session gate for append")
        proposal["operation"] = "replace"
        pjson.write_text(json.dumps(proposal), encoding="utf-8")
        self.cli("apply")

    def test_force_must_be_explicit_at_each_stage(self):
        self.record("alpha", "correction")
        self.propose(error="distinct qualifying sessions")
        self.assertFalse((self.state / "pending.json").exists())
        self.propose("--force")
        self.cli("apply", error="session gate")
        self.assertEqual(self.canon.read_text(), "- Original rule.\n")
        applied = json.loads(self.cli("apply", "--force"))
        self.assertEqual(applied["new_sha256"], hashlib.sha256(self.canon.read_bytes()).hexdigest())

    def test_line_limit_inclusive_and_rechecked_at_apply(self):
        self.canon.write_text("- Rule.\n" * 39)
        self.propose("--force")
        self.assertEqual(json.loads(self.cli("apply", "--force"))["lines"], 40)
        self.propose("--force", error="limit 40")
        self.propose("--force", "--replace-line", "- Rule.")
        path = self.state / "pending.json"
        proposal = json.loads(path.read_text())
        proposal["new_content"] += "- Extra.\n"
        path.write_text(json.dumps(proposal))
        before = self.canon.read_bytes()
        self.cli("apply", "--force", error="exceeds 40")
        self.assertEqual(self.canon.read_bytes(), before)

    def test_sha_mismatch_cannot_be_forced(self):
        self.propose("--base-sha", "0" * 64, "--force", error="SHA mismatch")
        self.propose("--force")
        self.canon.write_text("- Edited independently.\n")
        self.cli("apply", "--force", error="SHA mismatch")
        self.assertEqual(self.canon.read_text(), "- Edited independently.\n")

    def test_privacy_rejects_sensitive_text_before_persisting(self):
        for text in ("name@example.invalid", "password=example", "+1 (202) 555-0111"):
            with self.subTest(text=text):
                self.propose("--force", line="- Contact " + text, error="potential PII/secret")
                self.assertFalse((self.state / "pending.json").exists())

    def test_default_paths_are_under_dot_owner_lens(self):
        self.env["HOME"] = str(self.root)
        del self.env["OWNER_LENS_CANON"], self.env["OWNER_LENS_STATE_DIR"]
        self.record("alpha", "no_effect")
        self.assertTrue((self.root / ".owner-lens/state/events.jsonl").is_file())
        self.assertEqual(Path(json.loads(self.cli("status"))["canon_path"]),
                         self.root / ".owner-lens/owner-lens.md")
