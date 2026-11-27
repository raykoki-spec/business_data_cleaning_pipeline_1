"""
inspect_messy_data.py
Audits messy_sales.csv without scrolling through it: counts every kind of mess
and shows a few example rows for each. Works the same on 100 rows or 1,000,000.

Columns expected: customer, county, amount, phone, date

Usage:
    python inspect_messy_data.py
    python inspect_messy_data.py --file messy_sales.csv
"""

import argparse
import re
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).parent
PLACEHOLDERS = {"", "n/a", "na", "none", "null", "nan", "-", "--", "?", "unknown", "tbc", "tba"}
issues = []  # one line per problem found, printed at the end


def section(title):
    print(f"\n{'=' * 60}\n{title}\n{'=' * 60}")


def note(problem, count, total, examples=None):
    """Record a problem, print it, and show a few example values."""
    pct = count / total * 100 if total else 0
    line = f"{problem}: {count} ({pct:.1f}%)"
    print("  " + line)
    if examples is not None and len(examples):
        print("     e.g.", list(examples[:5]))
    if count:
        issues.append(line)


def pattern(value):
    """Describe a value's shape: digits -> 9, upper -> A, lower -> a, runs of letters collapsed.
    '21/09/2026' -> '99/99/9999'      'KES 59,000' -> 'A+ 99,999'      'Sep' -> 'Aa+'"""
    if pd.isna(value):
        return "<missing>"
    shape = "".join("9" if c.isdigit() else "A" if c.isupper() else "a" if c.islower() else c
                    for c in str(value))
    shape = re.sub(r"A{2,}", "A+", shape)
    return re.sub(r"a{2,}", "a+", shape)


def show_patterns(series, top=12):
    counts = series.map(pattern).value_counts(dropna=False)
    print(f"  {len(counts)} different patterns. Most common:")
    for shape, n in counts.head(top).items():
        print(f"     {n:>6}  {shape}")


def parse_dates(series):
    """Read mixed-format dates the safe way.
    ISO dates (2026-09-08) are read first on their own: with dayfirst=True, pandas would
    swap their month and day (9 Aug). Everything else is read day-first, as in Kenya."""
    iso = pd.to_datetime(series, format="%Y-%m-%d", errors="coerce")
    rest = pd.to_datetime(series[iso.isna()], dayfirst=True, errors="coerce", format="mixed")
    return iso.fillna(rest)


# ---------- the checks ----------

def overview(df):
    section("1. OVERVIEW")
    print(f"  Rows: {len(df):,}   Columns: {list(df.columns)}")
    print("\n  Missing (empty) cells per column:")
    for col in df.columns:
        note(f"{col} missing", df[col].isna().sum(), len(df))


def hidden_missing(df):
    section("2. HIDDEN MISSING VALUES (placeholders typed instead of a blank)")
    for col in df.columns:
        s = df[col].dropna().astype(str).str.strip().str.lower()
        hits = s[s.isin(PLACEHOLDERS)]
        if len(hits):
            note(f"{col} has placeholders", len(hits), len(df), hits.unique())


def duplicates(df):
    section("3. DUPLICATES AND STRAY SPACES")
    note("Exact duplicate rows", df.duplicated().sum(), len(df))
    for col in df.columns:
        s = df[col].dropna().astype(str)
        spaced = s[s != s.str.strip()]
        if len(spaced):
            note(f"{col} has leading/trailing spaces", len(spaced), len(df), spaced.map(repr).unique())


def check_county(df):
    section("4. COUNTY: spelling variants")
    raw = df["county"].dropna()
    clean = raw.str.strip().str.lower()
    print(f"  {raw.nunique()} different raw spellings, {clean.nunique()} after trim + lowercase")
    print("  All raw values and how often they appear:")
    for value, n in raw.value_counts().items():
        print(f"     {n:>6}  {value!r}")
    print("  Look for abbreviations (nrb, msa) and places that are really the same county.")


def check_amount(df):
    section("5. AMOUNT: formats and values")
    show_patterns(df["amount"])
    numbers = pd.to_numeric(df["amount"].dropna().astype(str).str.replace(r"[^\d.\-]", "", regex=True),
                            errors="coerce")
    note("Amounts that cannot be turned into a number", numbers.isna().sum(), len(df))
    note("Zero or negative amounts", (numbers <= 0).sum(), len(df))
    q1, q3 = numbers.quantile([0.25, 0.75])
    outliers = numbers[numbers > q3 + 3 * (q3 - q1)]
    note("Extreme high amounts (possible typos)", len(outliers), len(df), outliers.unique())
    print(f"  Range after stripping text: {numbers.min():,.0f} to {numbers.max():,.0f}")


def check_phone(df):
    section("6. PHONE: formats and validity")
    show_patterns(df["phone"])
    phone = df["phone"].dropna().astype(str).str.strip()
    digits = phone.str.replace(r"\D", "", regex=True)

    note("No digits at all (junk)", (digits == "").sum(), len(df), phone[digits == ""].unique())
    d = digits[digits != ""]
    starts_ok = d.str.match(r"^(0|254)")
    lost_zero = d[~starts_ok & (d.str.len() == 9)]
    note("Leading zero lost (9 digits)", len(lost_zero), len(df), lost_zero)

    # reduce everything that could be a number to its 9 core digits
    core = d.str.replace(r"^(254|0)", "", regex=True)
    wrong_length = core[core.str.len() != 9]
    note("Wrong length (a digit missing or extra)", len(wrong_length), len(df), phone[wrong_length.index])

    good = core[core.str.len() == 9]
    formats_per_number = phone[good.index].map(pattern).groupby(good).nunique()
    note("Numbers written in more than one format", (formats_per_number > 1).sum(), good.nunique())


def check_date(df):
    section("7. DATE: formats and validity")
    show_patterns(df["date"])
    dates = df["date"].dropna().astype(str).str.strip()
    parsed = parse_dates(dates)
    note("Cannot be read as a date", parsed.isna().sum(), len(df), dates[parsed.isna()].unique())

    # 03/04/2026 can be 3 April or 4 March: only a day-first rule settles it
    parts = dates.str.extract(r"^(\d{1,2})[/-](\d{1,2})[/-]\d{4}$").dropna().astype(int)
    ambiguous = parts[(parts[0] <= 12) & (parts[1] <= 12) & (parts[0] != parts[1])]
    note("Ambiguous day/month dates (day-first assumed)", len(ambiguous), len(df), dates[ambiguous.index])

    print(f"  Parsed range (day-first): {parsed.min().date()} to {parsed.max().date()}")
    note("Dates in the future", (parsed > pd.Timestamp.today()).sum(), len(df))


def final_summary(total):
    section("SUMMARY OF PROBLEMS FOUND")
    for line in issues:
        print("  -", line)
    print(f"\n  {len(issues)} kinds of problem across {total:,} rows.")


def main():
    parser = argparse.ArgumentParser(description="Audit a messy sales CSV.")
    parser.add_argument("--file", default=BASE_DIR / "messy_sales.csv")
    args = parser.parse_args()

    # dtype=str keeps phone numbers exactly as written (no lost zeros)
    df = pd.read_csv(args.file, dtype=str)

    overview(df)
    hidden_missing(df)
    duplicates(df)
    # each column check runs only if that column exists in the file
    for column, check in [("county", check_county), ("amount", check_amount),
                          ("phone", check_phone), ("date", check_date)]:
        if column in df.columns:
            check(df)
        else:
            print(f"\n(skipped the {column} check: no '{column}' column in this file)")
    final_summary(len(df))


if __name__ == "__main__":
    main()
