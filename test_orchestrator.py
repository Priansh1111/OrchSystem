import unittest
from datetime import date

from app import app
from orchestrator import analyze_text

SATURDAY = date(2026, 2, 28)
FRIDAY = date(2026, 3, 6)


def analyze(text, today=SATURDAY):
    return analyze_text(text, base_date=today)


class DateTests(unittest.TestCase):
    def deadline(self, text, today=SATURDAY):
        return analyze(text, today)["tasks"][0]["deadline"]

    def test_plain_weekday(self):
        self.assertEqual(self.deadline("Please send it by Friday."), "2026-03-06")

    def test_plain_weekday_on_that_day_means_next_one(self):
        text = "Please send it by Friday."
        self.assertEqual(self.deadline(text, FRIDAY), "2026-03-13")

    def test_this_weekday_can_be_today(self):
        text = "Please send it this Friday."
        self.assertEqual(self.deadline(text, FRIDAY), "2026-03-06")

    def test_explicit_date_beats_weekday(self):
        text = "Please send it by Friday, March 20."
        self.assertEqual(self.deadline(text), "2026-03-20")

    def test_first_weekday_mentioned_wins(self):
        text = "Please send it by Friday, not Monday."
        self.assertEqual(self.deadline(text), "2026-03-06")

    def test_afternoon_is_not_noon(self):
        text = "Please send it tomorrow afternoon."
        self.assertEqual(self.deadline(text), "2026-03-01")

    def test_ambiguous_phrase_matches_whole_words(self):
        self.assertEqual(self.deadline("Please send the collateral."), "")

    def test_defaults_to_local_date(self):
        result = analyze_text("Please send it today.")
        self.assertEqual(result["tasks"][0]["deadline"], date.today().isoformat())


class MeetingTests(unittest.TestCase):
    def test_keyword_inside_word_is_ignored(self):
        self.assertEqual(analyze("I run it locally.")["meetings"], [])

    def test_keyword_forms(self):
        for text in ("Two meetings today.", "Calls start at 3 PM.", "Syncing today."):
            with self.subTest(text):
                self.assertEqual(len(analyze(text)["meetings"]), 1)

    def test_multiple_meetings(self):
        result = analyze("Meet with Asha tomorrow at 3 PM. Call with Ben on Friday.")
        self.assertEqual(
            [(m["date"], m["time"], m["participants"]) for m in result["meetings"]],
            [("2026-03-01", "15:00", ["Asha"]), ("2026-03-06", "", ["Ben"])],
        )

    def test_later_mention_is_not_a_new_meeting(self):
        result = analyze("Let's meet tomorrow at 3 PM. The meeting will be short.")
        self.assertEqual(len(result["meetings"]), 1)

    def test_before_that_uses_nearest_meeting(self):
        result = analyze(
            "Meet tomorrow at 3 PM. Please send slides before that. "
            "Call on Friday at 10 AM. Please send notes before that."
        )
        self.assertEqual(
            [t["deadline"] for t in result["tasks"]],
            ["2026-03-01 15:00", "2026-03-06 10:00"],
        )


class LineTests(unittest.TestCase):
    def test_unpunctuated_lines_are_separate(self):
        result = analyze("- Please send the slides\n- Please book a room")
        self.assertEqual(
            [t["description"] for t in result["tasks"]],
            ["send the slides", "book a room"],
        )

    def test_wrapped_sentence_stays_together(self):
        result = analyze("Please send the slides\nby Friday.")
        self.assertEqual(result["tasks"][0]["deadline"], "2026-03-06")


class ReadmeTests(unittest.TestCase):
    def test_meeting_example(self):
        result = analyze(
            "Let's meet tomorrow at 3 PM to discuss the DAA assignment. "
            "Please send the slides before that."
        )
        self.assertEqual(result["meetings"][0]["title"], "DAA assignment")
        self.assertEqual(result["tasks"][0]["deadline"], "2026-03-01 15:00")

    def test_reminder_example(self):
        result = analyze("Remind me next week to review the final report.")
        self.assertEqual(result["reminders"][0]["reason"], "review the final report")
        self.assertEqual(result["reminders"][0]["suggested_time"], "next week")
        self.assertTrue(result["clarifications_needed"])


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_analyze(self):
        response = self.client.post(
            "/api/analyze",
            json={"text": "Meet on Friday.", "today": "2026-02-28", "engine": "rules"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["meetings"][0]["date"], "2026-03-06")

    def test_bad_input(self):
        for body in ({}, {"text": "Hi", "today": "nope"}, {"text": "Hi", "engine": "x"}):
            with self.subTest(body):
                response = self.client.post("/api/analyze", json=body)
                self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
