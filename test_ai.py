"""AI tests. The model is faked, so Ollama does not need to be running."""

import json
import threading
import unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

import ai_extractor
import engine
from ai_extractor import AIExtractionError, extract_with_ai

TODAY = date(2026, 2, 28)


def item(kind, text, when="", **fields):
    return {
        "type": kind,
        "text": text,
        "when": when,
        "participants": [],
        "assigned_to": "",
        "priority": "Medium",
        "confidence": 0.9,
        **fields,
    }


def extract(message, *items):
    reply = json.dumps({"items": items})
    with patch.object(ai_extractor, "_call_model", return_value=reply):
        return extract_with_ai(message, TODAY)


class ConversionTests(unittest.TestCase):
    def test_python_resolves_the_dates(self):
        result = extract(
            "Meet Asha on Friday at 3 PM. Send slides before that.",
            item("task", "Send slides", "before that"),
            item("meeting", "Meet Asha", "Friday at 3 PM", participants=["Asha"]),
        )
        self.assertEqual(
            result["meetings"],
            [
                {
                    "title": "Meet Asha",
                    "date": "2026-03-06",
                    "time": "15:00",
                    "participants": ["Asha"],
                    "confidence": 0.9,
                }
            ],
        )
        self.assertEqual(result["tasks"][0]["deadline"], "2026-03-06 15:00")
        self.assertEqual(result["clarifications_needed"], [])

    def test_unclear_back_reference_asks(self):
        result = extract(
            "Send it before that.", item("task", "Send it", "before that")
        )
        self.assertEqual(result["tasks"][0]["deadline"], "before that")
        self.assertEqual(len(result["clarifications_needed"]), 1)

    def test_vague_timing_asks(self):
        result = extract("Sync next week.", item("meeting", "Sync", "next week"))
        self.assertEqual(result["meetings"][0]["date"], "")
        self.assertIn("next week", result["clarifications_needed"][0])

    def test_invented_timing_is_dropped(self):
        result = extract("Send it.", item("task", "Send it", "by Friday"))
        self.assertEqual(result["tasks"][0]["deadline"], "")

    def test_reminders_and_follow_ups(self):
        result = extract(
            "Remind me to call Sam. I'll check back tomorrow.",
            item("reminder", "Call Sam"),
            item("follow_up", "Check back", "tomorrow"),
        )
        self.assertEqual(result["reminders"][0]["suggested_time"], "unspecified")
        self.assertEqual(result["follow_ups"][0]["suggested_date"], "2026-03-01")

    def test_invalid_reply(self):
        for reply in ("", "not json", '{"items": [{"type": "party"}]}'):
            with self.subTest(reply):
                with patch.object(ai_extractor, "_call_model", return_value=reply):
                    with self.assertRaises(AIExtractionError):
                        extract_with_ai("hi", TODAY)


class OllamaTests(unittest.TestCase):
    """Runs the real HTTP code against a small stand-in for Ollama."""

    def setUp(self):
        test = self
        self.status = 200
        self.reply = {"message": {"content": '{"items": []}'}, "done_reason": "stop"}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers["Content-Length"])
                test.sent = json.loads(self.rfile.read(length))
                body = json.dumps(test.reply).encode()
                self.send_response(test.status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(self.server.server_close)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.use_url(f"http://127.0.0.1:{self.server.server_port}")

    def use_url(self, url):
        env = patch.dict(
            "os.environ", {"ORCH_OLLAMA_URL": url, "ORCH_MODEL": "test-model"}
        )
        env.start()
        self.addCleanup(env.stop)

    def failure(self):
        with self.assertRaises(AIExtractionError) as caught:
            extract_with_ai("hi", TODAY)
        return str(caught.exception)

    def test_request(self):
        self.assertEqual(extract_with_ai("hello", TODAY)["meetings"], [])
        self.assertEqual(self.sent["model"], "test-model")
        self.assertIn("hello", self.sent["messages"][-1]["content"])
        self.assertIn("items", self.sent["format"]["properties"])

    def test_model_not_installed(self):
        self.status = 404
        self.assertIn("ollama pull test-model", self.failure())

    def test_server_error(self):
        self.status = 500
        self.assertIn("500", self.failure())

    def test_cut_off_reply(self):
        self.reply["done_reason"] = "length"
        self.assertIn("cut off", self.failure())

    def test_ollama_not_running(self):
        self.use_url("http://127.0.0.1:1")
        self.assertIn("not running", self.failure())


class EngineTests(unittest.TestCase):
    def test_uses_ai(self):
        with patch.object(engine, "extract_with_ai", return_value={"tasks": []}):
            result = engine.analyze_message("hi", TODAY)
        self.assertEqual(result["engine"], "ai")

    def test_falls_back_to_rules(self):
        error = AIExtractionError("it broke")
        with patch.object(engine, "extract_with_ai", side_effect=error):
            with self.assertLogs("engine", "WARNING"):
                result = engine.analyze_message("Please send it by Friday.", TODAY)
        self.assertEqual(result["engine"], "rules")
        self.assertIn("it broke", result["notice"])
        self.assertEqual(result["tasks"][0]["deadline"], "2026-03-06")

    def test_rules_mode_never_calls_ai(self):
        with patch.object(engine, "extract_with_ai") as ai:
            result = engine.analyze_message("hi", TODAY, engine="rules")
        ai.assert_not_called()
        self.assertEqual((result["engine"], result["notice"]), ("rules", ""))


if __name__ == "__main__":
    unittest.main()
