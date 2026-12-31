"""Compare the engines on hand-labelled messages.

Usage: python evaluate.py [--tuning]
The default is the held-out set. --tuning runs the messages used while writing
the prompt. Set ORCH_MODEL to score another model.

Each expected item is just its resolved timing, so a point needs the right kind
of item *and* the right date. Wording is not scored.
"""

import sys
import time
from collections import Counter
from datetime import date

from ai_extractor import AIExtractionError, extract_with_ai
from orchestrator import analyze_text

TODAY = date(2026, 2, 28)  # a Saturday

# (message, meetings, tasks, reminders, follow-ups)
TUNING = [
    ("Let's meet tomorrow at 3 PM to discuss the DAA assignment. Please send the slides before that.",
     ["2026-03-01 15:00"], ["2026-03-01 15:00"], [], []),
    ("Remind me on Thursday to call Sam.", [], [], ["2026-03-05"], []),
    ("Call with Ben on Friday.", ["2026-03-06"], [], [], []),
    ("Meet Asha on Monday at 10 AM and Ravi on Tuesday at 2 PM.",
     ["2026-03-02 10:00", "2026-03-03 14:00"], [], [], []),
    ("I owe you those slides, you'll have them by Wednesday.", [], ["2026-03-04"], [], []),
    ("Could you review the budget by March 10? It's urgent.", [], ["2026-03-10"], [], []),
    ("I run the server locally and it works fine.", [], [], [], []),
    ("Thanks for the great meeting yesterday!", [], [], [], []),
    ("I'll circle back on Tuesday about pricing.", [], [], [], ["2026-03-03"]),
    ("We need to finish the report by Monday. Remind me tomorrow to email Priya.",
     [], ["2026-03-02"], ["2026-03-01"], []),
    ("The logo needs to be ready by Friday. Can someone also book the room?",
     [], ["2026-03-06", ""], [], []),
    ("Let's sync next week about hiring.", ["undated"], [], [], []),
    ("Don't let me forget to renew the domain on March 15.", [], [], ["2026-03-15"], []),
    ("Hi! Hope you had a lovely weekend. Speak soon.", [], [], [], []),
]


# Never used to adjust the prompt or examples: this is the score to quote.
HELD_OUT = [
    ("Team standup tomorrow at 9:30 AM. Please update the board before then.",
     ["2026-03-01 09:30"], ["2026-03-01 09:30"], [], []),
    ("Remind me to pay the electricity bill on Friday.", [], [], ["2026-03-06"], []),
    ("I promised Neha the dataset, so I'll get it to her by Tuesday.", [], ["2026-03-03"], [], []),
    ("Coffee with Karan on Thursday at 4 PM?", ["2026-03-05 16:00"], [], [], []),
    ("The deployment script still needs fixing before March 12.", [], ["2026-03-12"], [], []),
    ("Yesterday's call went well and the client was happy.", [], [], [], []),
    ("Let me touch base with you on Wednesday about the internship.", [], [], [], ["2026-03-04"]),
    ("Please book the flights by Monday and send me the receipts by Friday.",
     [], ["2026-03-02", "2026-03-06"], [], []),
    ("Zoom with the design team on Monday at 11 AM. Remind me on Sunday to prepare the demo.",
     ["2026-03-02 11:00"], [], ["2026-03-01"], []),
    ("The weather is lovely today, isn't it?", [], [], [], []),
    ("We should meet sometime soon to plan the trip.", ["undated"], [], [], []),
    ("Could you proofread my essay? No rush.", [], [""], [], []),
    ("Interview with Meera on March 9 at 2 PM and with Dev on March 10 at 3 PM.",
     ["2026-03-09 14:00", "2026-03-10 15:00"], [], [], []),
    ("I basically recall everything from the lecture.", [], [], [], []),
]


def timings(result: dict) -> list[tuple[str, str]]:
    found = [
        ("meeting", f"{m['date']} {m['time']}".strip() or "undated")
        for m in result["meetings"]
    ]
    found += [("task", t["deadline"]) for t in result["tasks"]]
    found += [("reminder", r["suggested_time"]) for r in result["reminders"]]
    found += [("follow_up", f["suggested_date"]) for f in result["follow_ups"]]
    return found


def evaluate(name: str, extract, cases) -> None:
    hits = wanted_total = found_total = exact = 0
    start = time.perf_counter()
    print(f"\n== {name}")
    for text, meetings, tasks, reminders, follow_ups in cases:
        wanted = Counter(
            [("meeting", w) for w in meetings]
            + [("task", w) for w in tasks]
            + [("reminder", w) for w in reminders]
            + [("follow_up", w) for w in follow_ups]
        )
        found = Counter(timings(extract(text, TODAY)))
        hits += (wanted & found).total()
        wanted_total += wanted.total()
        found_total += found.total()
        if wanted == found:
            exact += 1
        else:
            print(f"MISS {text}\n  missing: {list((wanted - found).elements())}"
                  f"\n  extra:   {list((found - wanted).elements())}")
    seconds = (time.perf_counter() - start) / len(cases)
    print(f"Fully correct messages: {exact}/{len(cases)}")
    print(f"Items found: {hits}/{wanted_total}, wrong or extra: {found_total - hits}")
    print(f"Average time: {seconds:.2f}s per message")


def main() -> None:
    tuning = "--tuning" in sys.argv[1:]
    cases = TUNING if tuning else HELD_OUT
    print("Tuning set" if tuning else "Held-out set")
    evaluate("Rules", analyze_text, cases)
    try:
        evaluate("Local AI", extract_with_ai, cases)
    except AIExtractionError as error:
        print(f"Local AI could not run: {error}")


if __name__ == "__main__":
    main()
