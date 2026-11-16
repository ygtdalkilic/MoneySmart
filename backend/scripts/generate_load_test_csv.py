import csv
from pathlib import Path


ROW_COUNT = 1000

OUTPUT_FILE = (
    Path(__file__).resolve().parent
    / "load_test_1000_transactions.csv"
)


categories = [
    "Dining",
    "Groceries",
    "Transportation",
    "Entertainment",
    "Utilities",
]


with OUTPUT_FILE.open(
    "w",
    newline="",
    encoding="utf-8",
) as file:
    writer = csv.writer(file)

    writer.writerow([
        "date",
        "type",
        "category",
        "amount",
        "payment_method",
        "saving_goal",
        "note",
    ])

    for number in range(1, ROW_COUNT + 1):
        writer.writerow([
            "2026-10-15",
            "EXPENSE",
            categories[(number - 1) % len(categories)],
            "10.00",
            "Debit",
            "",
            f"Performance test transaction {number}",
        ])


print(
    f"Created {ROW_COUNT} rows at {OUTPUT_FILE}"
)