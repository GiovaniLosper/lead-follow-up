import csv
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from leads.core import Pipeline, priority_for

SAMPLE = Path(__file__).parent.parent / "data" / "sample_leads.csv"


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.now = datetime(2026, 12, 3, 14, 0)
        self.pipe = Pipeline(SAMPLE, self.out, lambda: self.now)

    def tearDown(self):
        self.tmp.cleanup()

    def test_priorities_match_whole_words(self):
        self.assertEqual(priority_for("URGENT help")[0], "hot")
        self.assertEqual(priority_for("send a quote")[0], "warm")
        self.assertEqual(priority_for("I love your facebook page")[0], "cool")

    def test_new_lead_is_logged_acknowledged_and_flagged(self):
        lead_id = self.pipe.add("Sam Lee", "sam@lee.example", "How much is a quote?")
        self.assertTrue((self.out / f"{lead_id}-acknowledgement.eml").exists())
        self.assertTrue((self.out / f"{lead_id}-sales-alert.eml").exists())
        self.assertIn(lead_id, (self.out / "leads.csv").read_text())

    def test_reminder_is_written_once_when_overdue(self):
        lead_id = self.pipe.add("Sam Lee", "sam@lee.example", "urgent")
        reminder = self.out / f"{lead_id}-reminder.eml"
        self.pipe.sweep()
        self.assertFalse(reminder.exists())
        self.now += timedelta(hours=2, minutes=1)
        self.pipe.sweep()
        self.assertTrue(reminder.exists())
        reminder.unlink()
        self.pipe.sweep()
        self.assertFalse(reminder.exists())

    def test_followed_up_lead_gets_no_reminder(self):
        lead_id = self.pipe.add("Sam Lee", "sam@lee.example", "urgent")
        self.pipe.follow_up(lead_id, "Hello", "On our way")
        self.now += timedelta(days=1)
        self.pipe.sweep()
        self.assertFalse((self.out / f"{lead_id}-reminder.eml").exists())

    def test_follow_up_persists_and_reopen_removes_it(self):
        self.pipe.follow_up("L-101", "Hello", "On our way")
        again = Pipeline(SAMPLE, self.out, lambda: self.now)
        with self.assertRaises(ValueError):
            again.follow_up("L-101", "Hello", "Twice")
        again.reopen("L-101")
        self.assertFalse((self.out / "L-101-follow-up.eml").exists())

    def test_bad_input_is_rejected(self):
        for name, email, message in (("", "a@b.example", "hi"),
                                     ("A", "a@b.example\nBcc: x@y.example", "hi"),
                                     ("A\nB", "a@b.example", "hi"),
                                     ("A", "a@b.example", "  ")):
            with self.assertRaises(ValueError):
                self.pipe.add(name, email, message)

    def test_sheet_cells_cannot_run_as_formulas(self):
        self.pipe.add("=2+2", "a@b.example", "hello")
        with open(self.out / "leads.csv", newline="") as handle:
            self.assertEqual(list(csv.DictReader(handle))[-1]["name"], "'=2+2")


if __name__ == "__main__":
    unittest.main()
