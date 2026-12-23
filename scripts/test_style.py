"""Tests for the scorer. Run: python -m unittest discover -s scripts"""
import json, unittest
from pathlib import Path
from style import score, METRICS

GOOD = "Fresh bread at dawn.\n\nWe bake at five. You eat at eight.\n\nVisit us today.\n\n#A #B #C"
DATA = Path(__file__).resolve().parent.parent / "data"


class ScorerTests(unittest.TestCase):
    def test_good_post_passes_everything(self):
        self.assertTrue(all(score(GOOD)[m] for m in METRICS))

    def test_hashtag_count(self):
        self.assertFalse(score(GOOD + " #D")["three_hashtags"])
        self.assertFalse(score(GOOD.replace(" #C", ""))["three_hashtags"])

    def test_em_dash(self):
        self.assertFalse(score(GOOD.replace("at dawn", "\u2014 at dawn"))["no_em_dashes"])

    def test_missing_blank_lines_fail_format_only(self):
        s = score(GOOD.replace("\n\n", "\n"))
        self.assertFalse(s["format_followed"])
        self.assertTrue(s["three_hashtags"])
        self.assertTrue(s["call_to_action"])
        self.assertTrue(score(GOOD.replace("\n\n", " "))["call_to_action"])

    def test_long_hook_and_long_body_fail_format(self):
        self.assertFalse(score(GOOD.replace("Fresh", "very " * 12 + "Fresh"))["format_followed"])
        self.assertFalse(score(GOOD.replace("We bake", "We " + "really " * 25 + "bake"))["format_followed"])

    def test_one_or_four_body_sentences_fail_format(self):
        self.assertFalse(score(GOOD.replace(" You eat at eight.", ""))["format_followed"])
        self.assertFalse(score(GOOD.replace("at eight.", "at eight. Yes. Really."))["format_followed"])

    def test_cta_wording_and_position_are_flexible(self):
        for cta in ("Don\u2019t miss out!", "So, come along.", "Hurry, book now!", "Today, try one."):
            self.assertTrue(score(GOOD.replace("Visit us today.", cta))["call_to_action"], cta)
        self.assertTrue(score("Hook\n\nOne thing. Visit us.\n\n#A #B #C")["call_to_action"])

    def test_no_cta(self):
        for text in ("We are open.", "Perfect for families."):
            self.assertFalse(score(GOOD.replace("Visit us today.", text))["call_to_action"], text)

    def test_dataset_is_clean_and_disjoint(self):
        seen, sizes = set(), {}
        for split in ("train", "valid", "test"):
            rows = [json.loads(l)["messages"] for l in (DATA / f"{split}.jsonl").read_text().splitlines()]
            sizes[split] = len(rows)
            for system, user, assistant in rows:
                self.assertNotIn(user["content"], seen)
                seen.add(user["content"])
                self.assertTrue(all(score(assistant["content"])[m] for m in METRICS))
        self.assertEqual(sizes, {"train": 200, "valid": 20, "test": 20})


if __name__ == "__main__":
    unittest.main()
