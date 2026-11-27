import pandas as pd
from pathlib import Path

def load(path):
    df = pd.read_csv("messy_sales.csv")
    print("==BEFORE CLEANING==")
    print("Shape:", df.shape)
    print("Missing values:")
    print(df.isnull().sum())
    print("Data types:")
    print(df.dtypes)

    return df

def clean_county(df):

    df["county"] = df["county"].str.lower().str.strip()


    county_fixes = {
        "nrb": "nairobi",
        "nkr": "nakuru",
        "msa": "mombasa",
        "ksm": "kisumu",
        "eldoret": "uasin gishu"
    }
    df["county"] = df["county"].replace(county_fixes)

    
    df["county"] = df["county"].str.title()
    return df


def clean_customer(df):
    df["customer"] = df["customer"].str.strip()
    return df


def clean_phone(df):
    """Standardise Kenyan mobile numbers to +254XXXXXXXXX. Invalid or missing numbers become NaN."""
    digits = df["phone"].str.strip().str.replace(r"\D", "", regex=True)   # keep digits only
    core = digits.str.replace(r"^(?:254|0)", "", regex=True)              # drop 254 or 0 prefix
    valid = core.str.fullmatch(r"[17]\d{8}", na=False)                    # 9 digits starting 7 or 1

    # counts for the README / audit trail
    wrong = digits.notna() & (digits != "") & ~valid
    print("PHONE")
    print("  missing (blank):           ", df["phone"].isna().sum())
    print("  junk (no digits):          ", (digits == "").sum())
    print("  wrong length (invalid):    ", wrong.sum())
    print("  leading zero restored:     ", (valid & ~digits.str.match(r"^(?:254|0)", na=False)).sum())
    print("  invalid examples:          ", df.loc[wrong, "phone"].unique()[:5].tolist())

    df["phone"] = ("+254" + core).where(valid)
    print("  valid numbers kept:        ", df["phone"].notna().sum())
    return df


def parse_dates(series):
    """ISO dates first (dayfirst=True would swap their month and day), then everything else day-first."""
    iso = pd.to_datetime(series, format="%Y-%m-%d", errors="coerce")
    rest = pd.to_datetime(series[iso.isna()], dayfirst=True, errors="coerce", format="mixed")
    return iso.fillna(rest)


def clean_date(df):
    """Convert mixed-format dates to real dates. Unreadable values become NaT (missing)."""
    raw = df["date"].str.strip()
    parsed = parse_dates(raw)

    # 03/04/2026 could be 3 April or 4 March: we assume day first, as in Kenya
    parts = raw.str.extract(r"^(\d{1,2})[/-](\d{1,2})[/-]\d{4}$").dropna().astype(int)
    ambiguous = ((parts[0] <= 12) & (parts[1] <= 12) & (parts[0] != parts[1])).sum()

    print("DATE")
    print("  missing (blank):           ", raw.isna().sum())
    print("  unreadable (set to NaT):   ", (raw.notna() & parsed.isna()).sum(),
          raw[raw.notna() & parsed.isna()].unique().tolist())
    print("  ambiguous, read day-first: ", ambiguous)
    print("  range:                     ", parsed.min().date(), "to", parsed.max().date())

    df["date"] = parsed
    return df

  
def clean_amount(df):
    
    df["amount_kes"] = (
        df["amount"]
        .str.replace(r"[^\d.]", "", regex=True)
        .replace("", None)
        .astype(float)  # float handles NaN; int does not
    )
    df = df.drop(columns=["amount"])
    return df

def handle_missing_data(df):
    df["county"] = df["county"].fillna("Unknown")
    df["customer"] = df["customer"].fillna("Walk-in Customer")
    df["phone"] = df["phone"].fillna("Unknown")
    df = df.dropna(subset=["amount_kes"])
    return df

def remove_duplicates(df):
    df = df.drop_duplicates()  
    return df

def run_pipeline(path_in, path_out):
    df = load(path_in)
    rows_start = len(df)
    df = clean_county(df)
    df = clean_customer(df)
    df = clean_phone(df)
    df = clean_date(df)
    df = clean_amount(df)
    df = handle_missing_data(df)
    df = remove_duplicates(df)
    print()
    print("==AFTER CLEANING==")
    print("Shape:", df.shape)
    print("Missing values:")
    print(df.isnull().sum())
    print("Data types:")
    print(df.dtypes)
    df.to_csv(path_out, index=False)
    print(f"{rows_start} rows in, {len(df)} rows out")

if __name__ == "__main__":
    run_pipeline("messy_sales.csv", "clean_sales.csv")