"""CLI script to import CSV knowledge base into SQLite or add a new medicine row.

Usage:
  python -m backend.import_data
  python -m backend.import_data --add
"""

import argparse
from backend.db import MEDICINE_COLUMNS, add_medicine_row, import_csv_to_db


def main() -> None:
    parser = argparse.ArgumentParser(description="Import medicine CSVs into SQLite or add a row.")
    parser.add_argument("--add", action="store_true", help="Interactively add a new medicine row.")
    args = parser.parse_args()

    if args.add:
        print("Add a new medicine to data/medicines.csv and SQLite.")
        print("Leave any unsure field blank (verified will be set to 'no').\n")
        row = {}
        for col in MEDICINE_COLUMNS:
            val = input(f"{col}: ").strip()
            row[col] = val
        new_id = add_medicine_row(row)
        print(f"Added medicine row with id={new_id}.")
    else:
        counts = import_csv_to_db()
        print(
            f"Imported {counts['medicines']} medicines and "
            f"{counts['interactions']} interactions into SQLite."
        )


if __name__ == "__main__":
    main()
