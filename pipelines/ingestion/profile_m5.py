
from pathlib import Path

import pandas as pd


DATA_DIR = Path("data/raw/m5")
CHUNK_SIZE = 5_000


def profile_sales(filename: str) -> None:
    """Profile the full sales dataset without loading it all at once."""

    file_path = DATA_DIR / filename
    identifier_columns = [
        "id",
        "item_id",
        "dept_id",
        "cat_id",
        "store_id",
        "state_id",
    ]

    row_count = 0
    missing_identifiers = 0
    duplicate_ids = 0
    total_units = 0
    missing_sales = 0
    negative_sales = 0
    zero_sales = 0
    minimum_sales = None
    maximum_sales = None
    identifiers_seen = set()

    for chunk in pd.read_csv(file_path, chunksize=CHUNK_SIZE):
        row_count += len(chunk)

        missing_identifiers += chunk[identifier_columns].isna().sum().sum()
        duplicate_ids += chunk["id"].duplicated().sum()

        duplicate_ids += chunk["id"].isin(identifiers_seen).sum()
        identifiers_seen.update(chunk["id"].tolist())

        sales_columns = [
            column for column in chunk.columns
            if column.startswith("d_")
        ]

        sales = chunk[sales_columns]

        missing_sales += int(sales.isna().sum().sum())
        negative_sales += int((sales < 0).sum().sum())
        zero_sales += int((sales == 0).sum().sum())
        total_units += int(sales.sum().sum())

        chunk_min = sales.min().min()
        chunk_max = sales.max().max()

        minimum_sales = (
            chunk_min if minimum_sales is None
            else min(minimum_sales, chunk_min)
        )
        maximum_sales = (
            chunk_max if maximum_sales is None
            else max(maximum_sales, chunk_max)
        )

    print(f"\nSALES PROFILE: {filename}")
    print("-" * 50)
    print(f"Total rows: {row_count:,}")
    print(f"Unique IDs: {len(identifiers_seen):,}")
    print(f"Duplicate IDs: {duplicate_ids:,}")
    print(f"Missing identifier values: {missing_identifiers:,}")
    print(f"Missing daily sales values: {missing_sales:,}")
    print(f"Negative daily sales values: {negative_sales:,}")
    print(f"Zero daily sales values: {zero_sales:,}")
    print(f"Total units sold: {total_units:,}")
    print(f"Minimum daily sales: {minimum_sales}")
    print(f"Maximum daily sales: {maximum_sales}")


def profile_prices() -> None:
    """Profile the full weekly selling-price dataset."""

    file_path = DATA_DIR / "sell_prices.csv"

    row_count = 0
    missing_values = 0
    nonpositive_prices = 0
    minimum_price = None
    maximum_price = None

    for chunk in pd.read_csv(file_path, chunksize=CHUNK_SIZE):
        row_count += len(chunk)
        missing_values += int(chunk.isna().sum().sum())
        nonpositive_prices += int((chunk["sell_price"] <= 0).sum())

        chunk_min = chunk["sell_price"].min()
        chunk_max = chunk["sell_price"].max()

        minimum_price = (
            chunk_min if minimum_price is None
            else min(minimum_price, chunk_min)
        )
        maximum_price = (
            chunk_max if maximum_price is None
            else max(maximum_price, chunk_max)
        )

    print("\nPRICE PROFILE: sell_prices.csv")
    print("-" * 50)
    print(f"Total rows: {row_count:,}")
    print(f"Missing values: {missing_values:,}")
    print(f"Nonpositive prices: {nonpositive_prices:,}")
    print(f"Minimum price: {minimum_price}")
    print(f"Maximum price: {maximum_price}")


def profile_calendar() -> None:
    """Check calendar record counts and key uniqueness."""

    calendar = pd.read_csv(DATA_DIR / "calendar.csv")

    print("\nCALENDAR PROFILE")
    print("-" * 50)
    print(f"Total rows: {len(calendar):,}")
    print(f"Duplicate dates: {calendar['date'].duplicated().sum():,}")
    print(f"Duplicate day IDs: {calendar['d'].duplicated().sum():,}")
    print(f"Missing values by column:")
    print(calendar.isna().sum().to_string())


if __name__ == "__main__":
    profile_calendar()
    profile_sales("sales_train_validation.csv")
    profile_sales("sales_train_evaluation.csv")
    profile_prices()
