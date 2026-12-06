from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import blind_eval as app


class ExportMarkdownTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "run"
        tasks = [{"id": name, "prompt": "Explain this:\n```\n</details>"} for name in ("one", "two", "three")]
        variants = {name: {"instructions": "Private instructions."} for name in ("baseline", "other")}
        app.prepare(self.root, tasks, variants, demo=True)
        plan = app.read_run(self.root)
        for task, reverse, lengths in zip(tasks, (False, True, False), ((4, 8), (8, 4), (4, 4))):
            a, b = ("other", "baseline") if reverse else ("baseline", "other")
            plan["pairs"][task["id"]]["key"] = {"A": a, "B": b}
            for letter, length in zip(app.LETTERS, lengths[::-1] if reverse else lengths):
                app.atomic_write(app.answer_path(self.root, task["id"], letter), "é x" + "!" * (length - 4) + "\n")
        app.write_json(self.root / "run.json", plan)

    def cli(self, *args):
        return subprocess.run([sys.executable, "-B", app.__file__, "export-md", self.root, *args],
                              capture_output=True, text=True, encoding="utf-8")

    def test_blind_stdout_needs_no_ballot(self):
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("**Answer A** (2 words, 4 characters)", result.stdout)
        self.assertIn("**Answer B** (2 words, 8 characters)", result.stdout)
        self.assertIn("````\nExplain this:\n```\n</details>\n````", result.stdout)
        for private in ("baseline", "other", "Private instructions.", "<summary>", "Vote:", "Wins"):
            self.assertNotIn(private, result.stdout)
        self.assertFalse((self.root / "votes.json").exists())

    def test_reveal_summary_and_collapsed_votes(self):
        app.write_json(self.root / "votes.json", {"three": "skip", "two": "A", "one": "tie"})
        target = self.root / "report.md"
        result = self.cli("--out", target, "--with-reveal")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        report = target.read_text(encoding="utf-8")
        self.assertIn("| Wins | 0 | 1 |", report)
        self.assertIn("| Avg characters | 5.3 | 5.3 |", report)
        self.assertIn("(other vs baseline, per task) | +16.7% |", report)
        self.assertIn("| Ties | 1 |", report)
        self.assertIn("| Skips | 1 |", report)
        self.assertLess(report.index("## Summary"), report.index("## one"))
        self.assertEqual(report.count("<details><summary>Reveal labels & verdict</summary>"), 3)
        section = report.split("## two")[1].split("## three")[0]
        self.assertLess(section.index("**Answer B**"), section.index("<details>"))
        self.assertIn("- A = other\n- B = baseline\n- Vote: A\n\n</details>", section)

    def test_invalid_or_partial_votes_leave_previous_report_intact(self):
        target = self.root / "report.md"
        target.write_text("previous")
        for votes in (None, {"one": "A"}, {"one": "A", "two": "", "three": "tie"}):
            with self.subTest(votes=votes):
                if votes is not None:
                    app.write_json(self.root / "votes.json", votes)
                result = self.cli("--with-reveal", "--out", target)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertEqual(target.read_text(), "previous")

    def test_missing_answer_rejected_in_both_modes(self):
        app.answer_path(self.root, "three", "B").unlink()
        for flags in ([], ["--with-reveal"]):
            result = self.cli(*flags)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("complete all answer pairs", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_output_cannot_replace_input(self):
        target = self.root / "run.json"
        before = target.read_bytes()
        for candidate in (target, self.root / "RUN.JSON", self.root / "ANSWERS" / "report.md"):
            with self.subTest(candidate=candidate):
                self.assertNotEqual(self.cli("--out", candidate).returncode, 0)
        self.assertEqual(target.read_bytes(), before)
