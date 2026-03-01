import argparse
import json
import re
from datetime import date, datetime, timedelta


MEETING_KEYWORDS = {
    "meet",
    "meeting",
    "call",
    "sync",
    "standup",
    "discussion",
    "discuss",
}

FOLLOW_UP_KEYWORDS = {
    "follow up",
    "follow-up",
    "circle back",
    "check back",
    "touch base",
}

REMINDER_KEYWORDS = {
    "remind me",
    "reminder",
}

HIGH_PRIORITY = {"urgent", "asap", "high priority", "critical", "immediately"}
LOW_PRIORITY = {"low priority", "whenever", "if possible", "when you can"}
AMBIGUOUS_TIME_PHRASES = {
    "next week",
    "this week",
    "next month",
    "this month",
    "later",
    "sometime",
    "soon",
    "end of week",
    "end of month",
}

WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def _ensure_sentence_spacing(text: str) -> str:
    return re.sub(r"([.!?])(?=[A-Za-z0-9])", r"\1 ", text)


def _split_sentences(text: str) -> list[str]:
    text = text.replace("\n", ". ")
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def _priority_from_text(text: str) -> str:
    text_l = text.lower()
    if any(k in text_l for k in HIGH_PRIORITY):
        return "High"
    if any(k in text_l for k in LOW_PRIORITY):
        return "Low"
    return "Medium"


def _parse_time(text: str) -> tuple[str | None, float]:
    text_l = text.lower()
    if "noon" in text_l:
        return "12:00", 0.85
    if "midnight" in text_l:
        return "00:00", 0.85

    match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text_l)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        meridiem = match.group(3)
        if meridiem == "pm" and hour != 12:
            hour += 12
        if meridiem == "am" and hour == 12:
            hour = 0
        return f"{hour:02d}:{minute:02d}", 0.9

    match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", text_l)
    if match:
        return f"{int(match.group(1)):02d}:{int(match.group(2)):02d}", 0.75

    return None, 0.0


def _extract_ambiguous_time_phrase(text: str) -> str:
    text_l = text.lower()
    for phrase in AMBIGUOUS_TIME_PHRASES:
        if phrase in text_l:
            return phrase
    return ""


def _parse_date(text: str, base_date: date) -> tuple[str | None, bool, float]:
    text_l = text.lower()

    if "today" in text_l:
        return base_date.isoformat(), False, 0.9
    if "tomorrow" in text_l:
        return (base_date + timedelta(days=1)).isoformat(), False, 0.9

    # next week is ambiguous without a specific day
    if "next week" in text_l:
        return None, True, 0.5

    # this week is ambiguous too
    if "this week" in text_l:
        return None, True, 0.5

    for weekday, idx in WEEKDAYS.items():
        if f"next {weekday}" in text_l:
            days_ahead = (idx - base_date.weekday() + 7) % 7
            days_ahead = 7 if days_ahead == 0 else days_ahead
            return (base_date + timedelta(days=days_ahead)).isoformat(), False, 0.75
        if f"this {weekday}" in text_l:
            days_ahead = (idx - base_date.weekday()) % 7
            return (base_date + timedelta(days=days_ahead)).isoformat(), False, 0.7

    # ISO date
    match = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text_l)
    if match:
        return f"{match.group(1)}-{match.group(2)}-{match.group(3)}", False, 0.95

    # Month name date, optionally with year
    match = re.search(
        r"\b([a-z]{3,9})\s+(\d{1,2})(?:,?\s+(\d{4}))?\b", text_l
    )
    if match and match.group(1) in MONTHS:
        year = int(match.group(3) or base_date.year)
        month = MONTHS[match.group(1)]
        day = int(match.group(2))
        try:
            return date(year, month, day).isoformat(), False, 0.85
        except ValueError:
            return None, True, 0.2

    # US numeric date (MM/DD[/YYYY])
    match = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", text_l)
    if match:
        month = int(match.group(1))
        day = int(match.group(2))
        year_raw = match.group(3)
        if year_raw:
            year = int(year_raw)
            if year < 100:
                year += 2000
        else:
            year = base_date.year
        try:
            return date(year, month, day).isoformat(), False, 0.75
        except ValueError:
            return None, True, 0.2

    return None, False, 0.0


def _extract_title(text: str) -> str:
    match = re.search(r"(?:discuss|discussion|talk about|review)\s+(.+)", text, re.I)
    if match:
        title = _normalize(match.group(1))
        title = re.sub(r"^(the|a|an)\s+", "", title, flags=re.I)
        return title.rstrip(" .,:;")[:120]
    match = re.search(r"(?:about|regarding|on)\s+(.+)", text, re.I)
    if match:
        title = _normalize(match.group(1))
        title = re.sub(r"^(the|a|an)\s+", "", title, flags=re.I)
        return title.rstrip(" .,:;")[:120]
    return "Meeting"


def _find_participants(text: str) -> list[str]:
    match = re.search(r"\bwith\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)", text)
    if match:
        return [match.group(1)]
    return []


def _extract_deadline(
    text: str, base_date: date, meeting_deadline: str | None
) -> tuple[str, list[str], float]:
    clarifications = []
    deadline = ""
    text_l = text.lower()

    if meeting_deadline and re.search(r"\b(before that|before then|by then)\b", text_l):
        return meeting_deadline, clarifications, 0.75

    time_str, time_conf = _parse_time(text)
    date_str, date_ambiguous, date_conf = _parse_date(text, base_date)

    if date_ambiguous:
        clarifications.append("Exact date needed for deadline")

    if date_str and time_str:
        deadline = f"{date_str} {time_str}"
    elif date_str:
        deadline = date_str
    elif time_str:
        deadline = time_str
    else:
        ambiguous_phrase = _extract_ambiguous_time_phrase(text)
        if ambiguous_phrase:
            deadline = ambiguous_phrase

    confidence = max(time_conf, date_conf)
    return deadline, clarifications, confidence


def _extract_tasks(
    sentences: list[str], base_date: date, meeting_deadline: str | None
) -> tuple[list[dict], list[str]]:
    tasks = []
    clarifications = []
    for sentence in sentences:
        sentence_l = sentence.lower()
        assigned_to = ""
        description = ""

        patterns = [
            r"\bplease\s+(.+)",
            r"\bcan you\s+(.+)",
            r"\bcould you\s+(.+)",
            r"\bneed you to\s+(.+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, sentence_l)
            if match:
                description = _normalize(sentence[match.start(1) :])
                assigned_to = ""
                break

        if not description:
            match = re.search(r"\bi(?:'ll| will)\s+(.+)", sentence_l)
            if match:
                description = _normalize(sentence[match.start(1) :])
                assigned_to = "Sender"

        if not description:
            match = re.search(r"\bwe need to\s+(.+)", sentence_l)
            if match:
                description = _normalize(sentence[match.start(1) :])
                assigned_to = "Team"

        if not description:
            continue

        deadline, deadline_clarifications, deadline_conf = _extract_deadline(
            sentence, base_date, meeting_deadline
        )
        clarifications.extend(deadline_clarifications)

        tasks.append(
            {
                "description": description.rstrip("."),
                "deadline": deadline,
                "priority": _priority_from_text(sentence),
                "assigned_to": assigned_to,
                "confidence": round(max(0.55, deadline_conf or 0.6), 2),
            }
        )

    return tasks, clarifications


def _extract_meeting(sentences: list[str], base_date: date) -> tuple[dict, list[str]]:
    meeting = {
        "exists": False,
        "title": "",
        "date": "",
        "time": "",
        "participants": [],
        "confidence": 0.0,
    }
    clarifications = []

    for sentence in sentences:
        sentence_l = sentence.lower()
        if not any(k in sentence_l for k in MEETING_KEYWORDS):
            continue

        meeting["exists"] = True
        meeting["title"] = _extract_title(sentence)
        meeting["participants"] = _find_participants(sentence)

        date_str, date_ambiguous, date_conf = _parse_date(sentence, base_date)
        time_str, time_conf = _parse_time(sentence)

        if date_str:
            meeting["date"] = date_str
        if time_str:
            meeting["time"] = time_str

        if date_ambiguous or (meeting["date"] == "" and "next" in sentence_l):
            clarifications.append("Exact date needed for meeting")

        meeting["confidence"] = round(max(0.6, date_conf, time_conf), 2)
        break

    return meeting, clarifications


def _extract_reminders(sentences: list[str], base_date: date) -> tuple[list[dict], list[str]]:
    reminders = []
    clarifications = []
    for sentence in sentences:
        sentence_l = sentence.lower()
        if not any(k in sentence_l for k in REMINDER_KEYWORDS):
            continue

        reason = sentence
        reason = re.sub(r"(?i)\b(remind me|reminder)\b", "", reason).strip()
        reason = re.sub(r"(?i)\bif possible,?\s*", "", reason).strip()
        match = re.search(r"(?i)\bto\s+(.+)", reason)
        if match:
            reason = match.group(1)
        reason = reason.rstrip(".")

        date_str, date_ambiguous, date_conf = _parse_date(sentence, base_date)
        time_str, time_conf = _parse_time(sentence)

        suggested_time = ""
        if date_str and time_str:
            suggested_time = f"{date_str} {time_str}"
        elif date_str:
            suggested_time = date_str
        elif time_str:
            suggested_time = time_str
        else:
            ambiguous_phrase = _extract_ambiguous_time_phrase(sentence)
            suggested_time = ambiguous_phrase or "unspecified"

        if date_ambiguous:
            clarifications.append("Exact date and time for reminder")

        reminders.append(
            {
                "reason": _normalize(reason) if reason else "Reminder",
                "suggested_time": suggested_time,
                "confidence": round(max(0.55, date_conf, time_conf), 2),
            }
        )

    return reminders, clarifications


def _extract_followups(sentences: list[str], base_date: date) -> tuple[list[dict], list[str]]:
    follow_ups = []
    clarifications = []
    for sentence in sentences:
        sentence_l = sentence.lower()
        if not any(k in sentence_l for k in FOLLOW_UP_KEYWORDS):
            continue

        action = sentence
        for k in FOLLOW_UP_KEYWORDS:
            action = re.sub(re.escape(k), "", action, flags=re.I)
        action = action.strip().rstrip(".")

        date_str, date_ambiguous, date_conf = _parse_date(sentence, base_date)
        time_str, time_conf = _parse_time(sentence)

        suggested_date = ""
        if date_str and time_str:
            suggested_date = f"{date_str} {time_str}"
        elif date_str:
            suggested_date = date_str
        elif time_str:
            suggested_date = time_str
        else:
            suggested_date = _extract_ambiguous_time_phrase(sentence)

        if date_ambiguous:
            clarifications.append("Exact date needed for follow-up")

        follow_ups.append(
            {
                "action": _normalize(action) if action else "Follow up",
                "suggested_date": suggested_date,
                "confidence": round(max(0.5, date_conf, time_conf), 2),
            }
        )

    return follow_ups, clarifications


def analyze_text(text: str, base_date: date | None = None) -> dict:
    base_date = base_date or datetime.utcnow().date()
    text = _ensure_sentence_spacing(text)
    text = _normalize(text)
    sentences = _split_sentences(text)

    meeting, meeting_clarifications = _extract_meeting(sentences, base_date)
    meeting_deadline = ""
    if meeting["date"]:
        meeting_deadline = meeting["date"]
        if meeting["time"]:
            meeting_deadline = f"{meeting_deadline} {meeting['time']}"

    tasks, task_clarifications = _extract_tasks(
        sentences, base_date, meeting_deadline or None
    )
    reminders, reminder_clarifications = _extract_reminders(sentences, base_date)
    follow_ups, followup_clarifications = _extract_followups(sentences, base_date)

    clarifications = []
    clarifications.extend(meeting_clarifications)
    clarifications.extend(task_clarifications)
    clarifications.extend(reminder_clarifications)
    clarifications.extend(followup_clarifications)

    return {
        "meeting": meeting,
        "tasks": tasks,
        "reminders": reminders,
        "follow_ups": follow_ups,
        "clarifications_needed": list(dict.fromkeys([c for c in clarifications if c])),
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract structured action items from messages."
    )
    parser.add_argument("text", nargs="?", help="Message text to analyze.")
    parser.add_argument(
        "--today",
        dest="today",
        help="Base date in YYYY-MM-DD for relative times.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    text = args.text

    if not text:
        text = input().strip()

    base_date = None
    if args.today:
        try:
            base_date = datetime.strptime(args.today, "%Y-%m-%d").date()
        except ValueError:
            base_date = None

    result = analyze_text(text, base_date=base_date)
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
