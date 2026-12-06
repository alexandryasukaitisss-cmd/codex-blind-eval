from pathlib import Path
import unittest

import blind_eval


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "owner-lens"


class OwnerLensExampleTest(unittest.TestCase):
    def test_example_is_valid_and_only_instructions_differ(self):
        tasks = blind_eval.load_toml(EXAMPLE / "tasks.toml", "tasks")
        variants = blind_eval.load_toml(EXAMPLE / "variants.toml", "variants")
        blind_eval.validate(tasks, variants)
        self.assertEqual(len(tasks), 12)
        lens = (EXAMPLE / "owner-lens.md").read_text(encoding="utf-8")
        self.assertEqual(len(lens.splitlines()), 12)
        settings = {"model": "gpt-6.2-sol", "model_reasoning_effort": "medium"}
        self.assertEqual(variants, {
            "baseline": {**settings, "instructions": ""},
            "owner-lens": {**settings, "instructions": lens},
        })
