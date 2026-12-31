import os
from datetime import datetime

from flask import Flask, jsonify, render_template, request

from engine import ENGINES, analyze_message

app = Flask(__name__)

# Longer messages would not fit in the model's context window.
MAX_TEXT_LENGTH = 10_000


@app.route("/")
def index() -> str:
    return render_template("index.html")


@app.route("/api/analyze", methods=["POST"])
def analyze() -> tuple:
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    today_raw = (data.get("today") or "").strip()

    if not text:
        return jsonify({"error": "Text is required"}), 400
    if len(text) > MAX_TEXT_LENGTH:
        return jsonify({"error": f"Text is over {MAX_TEXT_LENGTH} characters"}), 400

    engine = data.get("engine") or "auto"
    if engine not in ENGINES:
        return jsonify({"error": "Engine must be auto or rules"}), 400

    base_date = None
    if today_raw:
        try:
            base_date = datetime.strptime(today_raw, "%Y-%m-%d").date()
        except ValueError:
            return jsonify({"error": "Invalid date format, use YYYY-MM-DD"}), 400

    result = analyze_message(text, base_date=base_date, engine=engine)
    return jsonify(result), 200


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
