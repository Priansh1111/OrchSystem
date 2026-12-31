# AI Orchestration Engine Prototype

Rule-based prototype that extracts meetings, tasks, deadlines, follow-ups,
priorities, implicit commitments, and time references from a message.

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
