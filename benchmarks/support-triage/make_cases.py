"""Draws cases.csv from Banking77's test set.

    python benchmarks/support-triage/make_cases.py path/to/test.csv

The draw is random with a fixed seed, so the same test.csv always gives the same
cases: nobody picked the messages. Texts and labels are copied unchanged.
README.md says where test.csv comes from.
"""

import csv
import random
import sys
from pathlib import Path

SEED = 77
PER_INTENT = 15
# Four pairs of intents that are easy to mix up; the pair is the case's tag.
PAIRS = {
    "delivery": ("card_arrival", "card_delivery_estimate"),
    "card_security": ("lost_or_stolen_card", "compromised_card"),
    "unexpected_payment": ("card_payment_not_recognised", "transaction_charged_twice"),
    "refund": ("request_refund", "Refund_not_showing_up"),
}


def draw(rows):
    rng = random.Random(SEED)
    cases = []
    for tag, intents in PAIRS.items():
        for intent in intents:
            pool = [(n, r) for n, r in enumerate(rows, 1) if r["category"] == intent]
            for n, row in sorted(rng.sample(pool, PER_INTENT), key=lambda p: p[0]):
                # The row's position in test.csv, so each case can be traced back.
                cases.append((f"row_{n:04}", row["text"], intent, tag))
    return cases


def main(source):
    with open(source, encoding="utf-8", newline="") as file:
        cases = draw(list(csv.DictReader(file)))
    out = Path(__file__).with_name("cases.csv")
    with open(out, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("id", "message", "expected_output", "tags"))
        writer.writerows(cases)
    print(f"{len(cases)} cases written to {out}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python make_cases.py path/to/test.csv")
    main(sys.argv[1])
