
from pathlib import Path
import sqlite3
import tempfile

import pandas as pd


DATA_DIR = Path("data/raw/m5")
CHUNK_SIZE = 50_000


def inspect_sales_relationships():
    """Inspect product, department, category, and store relationships."""

    sales = pd.read_csv(
        DATA_DIR / "sales_train_evaluation.csv",
        usecols=[
            "item_id",
            "dept_id",
            "cat_id",
            "store_id",
            "state_id",
        ],
    )

    product_store_pairs = set(
        zip(sales["item_id"], sales["store_id"])
    )

    item_departments = sales.groupby("item_id")["dept_id"].nunique()
    item_categories = sales.groupby("item_id")["cat_id"].nunique()
    store_states = sales.groupby("store_id")["state_id"].nunique()

    print("\nSALES RELATIONSHIPS")
    print("-" * 50)
    print(f"Unique products: {sales['item_id'].nunique():,}")
    print(f"Unique stores: {sales['store_id'].nunique():,}")
    print(f"Unique departments: {sales['dept_id'].nunique():,}")
    print(f"Unique categories: {sales['cat_id'].nunique():,}")
    print(f"Unique states: {sales['state_id'].nunique():,}")
    print(f"Product/store combinations: {len(product_store_pairs):,}")

    print("\nConsistency checks:")
    print(
        "Products assigned to multiple departments:",
        int((item_departments > 1).sum()),
    )
    print(
        "Products assigned to multiple categories:",
        int((item_categories > 1).sum()),
    )
    print(
        "Stores assigned to multiple states:",
        int((store_states > 1).sum()),
    )

    return product_store_pairs


def validate_prices(product_store_pairs):
    """Validate price keys and references using a temporary SQLite database."""

    calendar = pd.read_csv(DATA_DIR / "calendar.csv")
    calendar_weeks = set(calendar["wm_yr_wk"].unique())

    total_rows = 0
    duplicate_keys = 0
    unmatched_product_stores = 0
    unmatched_weeks = 0

    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = Path(temp_dir) / "price_validation.db"

        with sqlite3.connect(db_path) as connection:
            connection.execute("""
                CREATE TABLE price_keys (
                    store_id TEXT,
                    item_id TEXT,
                    wm_yr_wk INTEGER,
                    PRIMARY KEY (store_id, item_id, wm_yr_wk)
                )
            """)

            for chunk in pd.read_csv(
                DATA_DIR / "sell_prices.csv",
                chunksize=CHUNK_SIZE,
            ):
                total_rows += len(chunk)

                for row in chunk.itertuples(index=False):
                    pair = (row.item_id, row.store_id)

                    if pair not in product_store_pairs:
                        unmatched_product_stores += 1

                    if row.wm_yr_wk not in calendar_weeks:
                        unmatched_weeks += 1

                before = connection.total_changes

                connection.executemany(
                    """
                    INSERT OR IGNORE INTO price_keys
                    (store_id, item_id, wm_yr_wk)
                    VALUES (?, ?, ?)
                    """,
                    chunk[
                        ["store_id", "item_id", "wm_yr_wk"]
                    ].itertuples(index=False, name=None),
                )

                inserted = connection.total_changes - before
                duplicate_keys += len(chunk) - inserted

                connection.commit()

    print("\nPRICE RELATIONSHIP VALIDATION")
    print("-" * 50)
    print(f"Total price records: {total_rows:,}")
    print(f"Duplicate price keys: {duplicate_keys:,}")
    print(
        "Price records with unknown product/store pairs:",
        f"{unmatched_product_stores:,}",
    )
    print(
        "Price records with unknown calendar weeks:",
        f"{unmatched_weeks:,}",
    )


if __name__ == "__main__":
    product_store_pairs = inspect_sales_relationships()
    validate_prices(product_store_pairs)
