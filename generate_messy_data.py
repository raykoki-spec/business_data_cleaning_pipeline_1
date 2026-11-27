"""
generate_messy_data.py
Creates messy_sales.csv: a deliberately dirty sales dataset for practising
data cleaning with pandas (Messy Business Data lesson).

Columns: customer, county, amount, phone, date
         (amount is TEXT, e.g. "KES 45,000"; phone and date are messy TEXT too)

Mess included:
  - missing customer names, counties and amounts (empty cells)
  - exact duplicate rows
  - county spelling variants: "NAIROBI", "nairobi", " Kisumu ", "nrb", "msa"
  - amounts stored as text: "KES 45,000", "kes 45000", "Ksh 45,000", "45,000"
  - stray spaces around customer names
  - phone numbers in many formats: "0712345678", "+254712345678", "254712345678",
    "0712 345 678", "0712-345-678", "712345678" (leading zero lost), a digit short,
    junk ("N/A", "-", "none") and blanks. The same customer appears in different formats.
  - dates in mixed formats: "2026-09-21", "21/09/2026", "21-09-2026", "21 Sep 2026",
    "September 21, 2026", plus blanks and junk ("N/A", "TBC")

The phone numbers are randomly generated. They are not real contacts, and any
resemblance to a real number is a coincidence.

The original three columns come out exactly as before for the same --seed,
because phone and date use their own random generator.

Usage:
    python generate_messy_data.py
    python generate_messy_data.py --rows 200 --out messy_sales.csv --seed 7
"""

import argparse
import random
from datetime import date, timedelta

import pandas as pd

CUSTOMERS = [
    "Baraka", "Hassan", "Kiptoo", "Wanjiku", "Achieng", "Mwangi",
    "Otieno", "Chebet", "Njeri", "Kamau", "Atieno", "Mutiso",
    "Naliaka", "Barasa", "Jelimo", "Omondi", "Wafula", "Akinyi",
]

# canonical county -> messy variants (abbreviations)
COUNTIES = {
    "Nairobi": ["nrb", "NRB"],
    "Mombasa": ["msa", "MSA"],
    "Kisumu": ["ksm"],
    "Nakuru": ["nkr"],
    "Uasin Gishu": ["Eldoret"],
    "Kiambu": [],
    "Machakos": [],
}


def messy_county(name):
    """Randomly mangle a county name."""
    style = random.choice(["clean", "clean", "lower", "upper", "spaces", "abbrev"])
    if style == "lower":
        return name.lower()
    if style == "upper":
        return name.upper()
    if style == "spaces":
        return f"  {name} "
    if style == "abbrev" and COUNTIES[name]:
        return random.choice(COUNTIES[name])
    return name


def messy_amount(value):
    """Turn a number into a text amount in an inconsistent format."""
    style = random.choice(["kes", "kes", "kes", "lower", "ksh", "plain"])
    if style == "kes":
        return f"KES {value:,}"
    if style == "lower":
        return f"kes {value}"
    if style == "ksh":
        return f"Ksh {value:,}"
    return f"{value:,}"


# ---------- phone numbers ----------

def make_phone_pool(rng):
    """Give every customer one fixed 9-digit base number (Kenyan mobile: 7XXXXXXXX or 1XXXXXXXX)."""
    pool = {}
    for name in CUSTOMERS:
        first = rng.choices(["7", "1"], weights=[80, 20])[0]
        pool[name] = first + "".join(rng.choice("0123456789") for _ in range(8))
    return pool


def messy_phone(base, rng):
    """Write the same number in an inconsistent format (or break it)."""
    style = rng.choices(
        ["local", "plus254", "254", "spaced", "dashed", "lost_zero", "short", "junk", "blank"],
        weights=[40, 15, 10, 10, 7, 8, 3, 3, 4],
    )[0]
    local = "0" + base                       # 0712345678
    if style == "local":
        return local
    if style == "plus254":
        return "+254" + base
    if style == "254":
        return "254" + base
    if style == "spaced":
        return f"{local[:4]} {local[4:7]} {local[7:]}"
    if style == "dashed":
        return f"{local[:4]}-{local[4:7]}-{local[7:]}"
    if style == "lost_zero":                 # what Excel does to numbers
        return base
    if style == "short":                     # a digit missing
        return local[:-1]
    if style == "junk":
        return rng.choice(["N/A", "-", "none"])
    return None


# ---------- sale dates ----------

DATE_START = date(2026, 9, 1)
DATE_DAYS = 80                               # 1 Sep to 20 Nov 2026
DATE_FORMATS = {
    "iso": "%Y-%m-%d",                       # 2026-09-21
    "slash": "%d/%m/%Y",                     # 21/09/2026  (day first)
    "dash": "%d-%m-%Y",                      # 21-09-2026
    "short_month": "%d %b %Y",               # 21 Sep 2026
    "long_month": "%B %d, %Y",               # September 21, 2026
}


def messy_date(rng):
    """Pick a random sale date and write it in a random format (or break it)."""
    roll = rng.random()
    if roll < 0.06:
        return None                          # missing
    if roll < 0.09:
        return rng.choice(["N/A", "TBC", "unknown"])
    d = DATE_START + timedelta(days=rng.randint(0, DATE_DAYS))
    fmt = rng.choices(list(DATE_FORMATS.values()), weights=[20, 35, 15, 20, 10])[0]
    return d.strftime(fmt)


def generate(rows=100, seed=42):
    random.seed(seed)
    rng = random.Random(seed + 1)            # separate generator, so the old columns don't change
    phones = make_phone_pool(rng)
    data = []

    for _ in range(rows):
        customer = random.choice(CUSTOMERS)
        county = messy_county(random.choice(list(COUNTIES)))
        amount = messy_amount(random.randint(2, 200) * 500)

        phone = messy_phone(phones[customer], rng)
        sale_date = messy_date(rng)

        if random.random() < 0.08:
            customer = f" {customer} "

        # missing values
        if random.random() < 0.10:
            customer = None
            if rng.random() < 0.5:           # unknown buyer, often no phone either
                phone = None
        if random.random() < 0.12:
            county = None
        if random.random() < 0.10:
            amount = None

        data.append({"customer": customer, "county": county, "amount": amount,
                     "phone": phone, "date": sale_date})

    # exact duplicate rows (about 8% of the data)
    for row in random.sample(data, k=max(1, rows // 12)):
        data.append(dict(row))

    random.shuffle(data)
    return pd.DataFrame(data)


def main():
    parser = argparse.ArgumentParser(description="Generate a messy sales CSV.")
    parser.add_argument("--rows", type=int, default=100, help="base number of rows")
    parser.add_argument("--out", default="messy_sales.csv", help="output file name")
    parser.add_argument("--seed", type=int, default=42, help="random seed")
    args = parser.parse_args()

    df = generate(args.rows, args.seed)
    df.to_csv(args.out, index=False)

    print(f"Saved {len(df)} rows to {args.out}")
    print("\nMissing values:")
    print(df.isna().sum().to_string())
    print(f"Duplicate rows: {df.duplicated().sum()}")
    print("\nPreview:")
    print(df.head(8).to_string())


if __name__ == "__main__":
    main()
