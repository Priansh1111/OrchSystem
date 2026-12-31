# AI Orchestration Engine

Turns an email, chat message or note into structured meetings, tasks, reminders
and follow-ups.

Everything runs on your own computer: no API key, no cost, and messages are never
sent to an outside service.

## How it works

```
message -> engine.py -> ai_extractor.py (local LLM through Ollama)
                  \-> orchestrator.py (rules, if the AI fails)
        -> the same JSON either way
```

- **The model finds, Python calculates.** The LLM picks out the items and copies
  their timing words. The date rules turn "Friday at 3 PM" into a date, because
  small models are unreliable at calendar arithmetic.
- **Structured output.** Ollama is given a JSON schema and Pydantic checks the
  reply. All items share one list, so nothing is filed under two types.
- **Made-up timing is dropped.** Timing words that are not in the message are
  ignored.
- **Fallback.** If Ollama is not running or its reply is unusable, the rules
  answer instead. `engine` and `notice` in the output say which ran and why.

## AI setup

Requires Python 3.10 or later and [Ollama](https://ollama.com). Without Ollama
the app still works, using the rules.

```
ollama pull qwen3:4b
```

Set `ORCH_MODEL` to use another installed model, and `ORCH_OLLAMA_URL` if Ollama
is not at `http://127.0.0.1:11434`.

## Results

Scored on 14 hand-written messages that were not used while writing the prompt.
A message counts only if every item has the right type and date.

| Engine | Fully correct | Items found | Wrong or extra | Time per message |
| --- | --- | --- | --- | --- |
| Rules | 8/14 | 9/15 | 1 | instant |
| Local AI (`qwen3:4b`) | 13/14 | 14/15 | 1 | 1.65 s (RTX 3050 laptop) |

This is a small set, so treat it as a guide. Run it yourself with
`python evaluate.py`.

## Usage

Single-line input:
```
python orchestrator.py "Let's meet tomorrow at 3 PM to discuss the DAA assignment. Please send the slides before that."
```

Provide a base date for relative time resolution:
```
python orchestrator.py "Remind me next week to review the final report." --today 2026-02-28
```

## UI (Web App)

Install dependencies:
```
pip install -r requirements.txt
```

Start the server:
```
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

Debug mode is off by default. Set the environment variable `FLASK_DEBUG=1` to
turn it on for local development.

## Tests

```
python -m unittest
```

## Output

The script prints strict JSON with this structure:

```
{
  "engine": "ai/rules",
  "notice": "",
  "meetings": [
    {
      "title": "",
      "date": "",
      "time": "",
      "participants": [],
      "confidence": 0-1
    }
  ],
  "tasks": [
    {
      "description": "",
      "deadline": "",
      "priority": "Low/Medium/High",
      "assigned_to": "",
      "confidence": 0-1
    }
  ],
  "reminders": [
    {
      "reason": "",
      "suggested_time": "",
      "confidence": 0-1
    }
  ],
  "follow_ups": [
    {
      "action": "",
      "suggested_date": "",
      "confidence": 0-1
    }
  ],
  "clarifications_needed": []
}
```
"# OrchSystem" 
