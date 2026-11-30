"""Scores SUS responses. Odd statements count (answer - 1), even statements count (5 - answer), and the sum is multiplied by 2.5."""
import csv
import statistics
import sys
from pathlib import Path

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "results" / "sus_responses.csv"
if not path.exists():
    sys.exit(f"No responses yet. Create {path} with the columns tester,q1,...,q10 (see eval/sus_questionnaire.md).")
scores = []
with open(path, newline="", encoding="utf-8") as handle:
    for row in csv.DictReader(handle):
        answers = [int(row[f"q{i}"]) for i in range(1, 11)]
        if any(not 1 <= a <= 5 for a in answers):
            sys.exit(f"{row.get('tester', '?')}: every answer must be between 1 and 5")
        total = sum((a - 1) if i % 2 == 0 else (5 - a) for i, a in enumerate(answers))
        scores.append(total * 2.5)
        print(f"{row.get('tester', '?'):<16} {total * 2.5:5.1f}")
if scores:
    print(f"\nTesters {len(scores)}   mean {statistics.mean(scores):.1f}   median {statistics.median(scores):.1f}")
