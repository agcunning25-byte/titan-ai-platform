
from pathlib import Path
import sqlite3
import tempfile

import pandas as pd


DATA_DIR = Path("data/raw/m5")
CHUNK_SIZE = 50_000


def main():
    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = Path(temp_dir) / "coverage.db"

        with sqlite3.connect(db_path) as connection:
            connection.executescript("""
                CREATE TABLE product_stores (
                    item_id TEXT,
                    store_id TEXT,
                    PRIMARY KEY (item_id, store_id)
                );

                CREATE TABLE calendar_weeks (
                    wm_yr_wk INTEGER PRIMARY KEY
                );

                CREATE TABLE prices (
                    item_id TEXT,
                    store_id TEXT,
                    wm_yr_wk INTEGER,
                    PRIMARY KEY (item_id, store_id, wm_yr_wk)
                );
            """)

            # Load unique product/store combinations.
            sales = pd.read_csv(
                DATA_DIR / "sales_train_evaluation.csv",
                usecols=["item_id", "store_id"],
            ).drop_duplicates()

            connection.executemany(
                "INSERT INTO product_stores VALUES (?, ?)",
                sales.itertuples(index=False, name=None),
            )

            # Use only weeks represented by the evaluation sales history.
            calendar = pd.read_csv(
                DATA_DIR / "calendar.csv",
                usecols=["d", "wm_yr_wk"],
            )

            evaluation_days = {
                f"d_{i}" for i in range(1, 1942)
            }

            calendar = calendar[
                calendar["d"].isin(evaluation_days)
            ]

            weeks = calendar["wm_yr_wk"].drop_duplicates()

            connection.executemany(
                "INSERT OR IGNORE INTO calendar_weeks VALUES (?)",
                [(int(week),) for week in weeks],
            )

            # Load price keys in chunks.
            for chunk in pd.read_csv(
                DATA_DIR / "sell_prices.csv",
                chunksize=CHUNK_SIZE,
                usecols=["item_id", "store_id", "wm_yr_wk"],
            ):
                connection.executemany(
                    "INSERT OR IGNORE INTO prices VALUES (?, ?, ?)",
                    chunk[
                        ["item_id", "store_id", "wm_yr_wk"]
                    ].itertuples(index=False, name=None),
                )

            # Compare every product/store against every relevant week.
                result = connection.execute("""
                WITH price_bounds AS (
                    SELECT
                        item_id,
                        store_id,
                        MIN(wm_yr_wk) AS first_week,
                        MAX(wm_yr_wk) AS last_week
                    FROM prices
                    GROUP BY item_id, store_id
                ),
                expected_weeks AS (
                    SELECT
                        b.item_id,
                        b.store_id,
                        cw.wm_yr_wk
                    FROM price_bounds b
                    JOIN calendar_weeks cw
                        ON cw.wm_yr_wk BETWEEN
                            b.first_week AND b.last_week
                )
                SELECT
                    COUNT(*) AS expected_records,
                    SUM(
                        CASE WHEN p.item_id IS NULL
                        THEN 1 ELSE 0 END
                    ) AS missing_records
                FROM expected_weeks e
                LEFT JOIN prices p
                    ON p.item_id = e.item_id
                    AND p.store_id = e.store_id
                    AND p.wm_yr_wk = e.wm_yr_wk
            """).fetchone()

            expected, missing = result

            no_price_pairs = connection.execute("""
                SELECT COUNT(*)
                FROM product_stores ps
                LEFT JOIN (
                    SELECT DISTINCT item_id, store_id
                    FROM prices
                ) p
                    ON p.item_id = ps.item_id
                    AND p.store_id = ps.store_id
                WHERE p.item_id IS NULL
            """).fetchone()[0]

            print("\nPRICE COVERAGE WITHIN RECORDED PRICE HISTORY")
            print("-" * 50)
            print(f"Expected records: {expected:,}")
            print(f"Missing records: {missing:,}")
            print(f"Coverage: {(1 - missing / expected) * 100:.2f}%")
            print(f"Product/store pairs with no price history: {no_price_pairs:,}")


if __name__ == "__main__":
    main()
