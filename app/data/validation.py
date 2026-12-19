import csv
import io

import pandas as pd

# Columns we recognize as meaning "date"
DATE_COLUMN_ALIASES = ["date", "transaction date", "txn date", "value date"]

# Columns we recognize as meaning "description"
DESCRIPTION_COLUMN_ALIASES = ["description", "narration", "remarks", "particulars"]

# Columns we recognize as meaning "amount" (single signed column)
AMOUNT_COLUMN_ALIASES = ["amount", "txn amount"]

# Columns we recognize as separate debit/credit columns
DEBIT_COLUMN_ALIASES = [
    "debit", "withdrawal", "debit amount", "debit amt", "withdrawal amt", "dr amount", "dr",
]
CREDIT_COLUMN_ALIASES = [
    "credit", "deposit", "credit amount", "credit amt", "deposit amt", "cr amount", "cr",
]

# How far down a file we look for the real column headings
MAX_LINES_TO_SEARCH = 200


class CSVValidationError(Exception):
    """Raised when an uploaded CSV fails basic structural checks."""
    pass


def _normalize_column_name(col: str) -> str:
    """Lowercase and strip whitespace so 'Date ' and 'date' match the same alias."""
    return col.strip().lower()


def _column_flags(normalized_columns: list) -> tuple:
    """Which of the four things we need are present: date, description, amount, debit+credit."""
    has_date = any(alias in normalized_columns for alias in DATE_COLUMN_ALIASES)
    has_description = any(alias in normalized_columns for alias in DESCRIPTION_COLUMN_ALIASES)
    has_amount = any(alias in normalized_columns for alias in AMOUNT_COLUMN_ALIASES)
    has_debit_credit = (
        any(alias in normalized_columns for alias in DEBIT_COLUMN_ALIASES)
        and any(alias in normalized_columns for alias in CREDIT_COLUMN_ALIASES)
    )
    return has_date, has_description, has_amount, has_debit_credit


def _find_header_line(lines: list):
    """
    Many bank exports start with account details (name, branch, statement period)
    and only then show the real table. Find the line holding the column headings:
    the first line that has a date, a description and an amount (or debit/credit).
    Returns its position, or None if no such line exists.
    """
    for position, line in enumerate(lines[:MAX_LINES_TO_SEARCH]):
        try:
            cells = next(csv.reader([line]))
        except (csv.Error, StopIteration):
            continue
        has_date, has_description, has_amount, has_debit_credit = _column_flags(
            [_normalize_column_name(cell) for cell in cells]
        )
        if has_date and has_description and (has_amount or has_debit_credit):
            return position
    return None


def _table_text(text: str) -> str:
    """
    Return just the transaction table. If the file has account details above the
    table, they are skipped, and so are the printed notes after the first blank
    line below the table.
    """
    lines = text.splitlines()
    start = _find_header_line(lines)
    if start is None:
        return text  # no recognisable headings: read the file as it is

    if start == 0:
        return text  # an ordinary CSV that begins with its headings

    table_lines = []
    for line in lines[start:]:
        if not line.strip(", \t"):  # a blank line ends the table
            break
        table_lines.append(line)
    return "\n".join(table_lines)


def validate_csv_structure(file_path: str) -> pd.DataFrame:
    """
    Performs basic structural validation on an uploaded CSV file.
    Raises CSVValidationError with a clear message if the file is unusable.
    Returns the loaded DataFrame if validation passes.
    """
    try:
        with open(file_path, encoding="utf-8-sig", newline="") as handle:
            text = handle.read()
    except UnicodeDecodeError:
        raise CSVValidationError("The file encoding is not supported. Please upload a UTF-8 encoded CSV.")

    try:
        # index_col=False: some banks end every row with an extra comma, which would
        # otherwise make pandas treat the first column as row labels
        df = pd.read_csv(io.StringIO(_table_text(text)), index_col=False)
    except pd.errors.EmptyDataError:
        raise CSVValidationError("The uploaded file is empty.")
    except pd.errors.ParserError:
        raise CSVValidationError("The uploaded file is not a valid CSV.")

    if df.empty:
        raise CSVValidationError("The CSV file contains no data rows.")

    if len(df.columns) < 2:
        raise CSVValidationError("The CSV file does not have enough columns to be a transaction statement.")

    normalized_columns = [_normalize_column_name(c) for c in df.columns]
    has_date, has_description, has_amount, has_debit_credit = _column_flags(normalized_columns)

    if not has_date:
        raise CSVValidationError(
            "Could not find a date column. Expected one of: " + ", ".join(DATE_COLUMN_ALIASES)
        )

    if not has_description:
        raise CSVValidationError(
            "Could not find a description column. Expected one of: " + ", ".join(DESCRIPTION_COLUMN_ALIASES)
        )

    if not (has_amount or has_debit_credit):
        raise CSVValidationError(
            "Could not find an amount column, or debit/credit columns. "
            f"Expected one of: {', '.join(AMOUNT_COLUMN_ALIASES)}, "
            f"or both a debit column ({', '.join(DEBIT_COLUMN_ALIASES)}) "
            f"and a credit column ({', '.join(CREDIT_COLUMN_ALIASES)})."
        )

    return df