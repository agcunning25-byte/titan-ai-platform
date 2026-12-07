
from pathlib import Path

import duckdb


# --------------------------------------------------
# Configuration
# --------------------------------------------------

DATA_DIR = Path("data/raw/m5")
OUTPUT_DIR = Path("data/processed/m5")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SALES_FILE = DATA_DIR / "sales_train_evaluation.csv"
CALENDAR_FILE = DATA_DIR / "calendar.csv"
PRICES_FILE = DATA_DIR / "sell_prices.csv"

# Set to an integer for a prototype, or None for the full dataset.
SAMPLE_SIZE = None

SAMPLE_LIMIT = (
    f"LIMIT {SAMPLE_SIZE}"
    if SAMPLE_SIZE is not None
    else ""
)

OUTPUT_FILE = (
    OUTPUT_DIR / (
        "sales_prototype.parquet"
        if SAMPLE_SIZE is not None
        else "sales_full.parquet"
    )
)

# --------------------------------------------------
# Connect to DuckDB
# --------------------------------------------------

TEMP_DIR = OUTPUT_DIR / "duckdb_temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

connection = duckdb.connect()

connection.execute("SET memory_limit = '4GB'")
connection.execute("SET threads = 4")
connection.execute(f"SET temp_directory = '{TEMP_DIR}'")


# --------------------------------------------------
# Transformation
# --------------------------------------------------

query = f"""
WITH sales_sample AS (
    SELECT *
    FROM read_csv_auto('{SALES_FILE}')
    {SAMPLE_LIMIT}
),

sales_long AS (
    UNPIVOT sales_sample
    ON COLUMNS(* EXCLUDE (
        id,
        item_id,
        dept_id,
        cat_id,
        store_id,
        state_id
    ))
    INTO
        NAME day_id
        VALUE units_sold
),

sales_enriched AS (
    SELECT
        s.item_id,
        s.dept_id,
        s.cat_id,
        s.store_id,
        s.state_id,
        c.date,
        c.d,
        c.wm_yr_wk,
        CAST(s.units_sold AS INTEGER) AS units_sold,
        p.sell_price,
        c.weekday,
        c.month,
        c.year,
        c.event_name_1,
        c.event_type_1,
        c.event_name_2,
        c.event_type_2,
        c.snap_CA,
        c.snap_TX,
        c.snap_WI
    FROM sales_long s
    INNER JOIN read_csv_auto('{CALENDAR_FILE}') c
        ON s.day_id = c.d
    LEFT JOIN read_csv_auto('{PRICES_FILE}') p
        ON s.item_id = p.item_id
        AND s.store_id = p.store_id
        AND c.wm_yr_wk = p.wm_yr_wk
)

SELECT *
FROM sales_enriched
"""

connection.execute(f"""
    COPY ({query})
    TO '{OUTPUT_FILE}'
    (FORMAT PARQUET, COMPRESSION ZSTD)
""")

print(f"Dataset created: {OUTPUT_FILE}")

# --------------------------------------------------
# Validate the output
# --------------------------------------------------

result = connection.execute(f"""
    SELECT
        COUNT(*) AS total_records,
        COUNT(DISTINCT (item_id, store_id, d)) AS unique_sales_keys,
        COUNT(DISTINCT item_id) AS unique_products,
        COUNT(DISTINCT store_id) AS unique_stores,
        MIN(date) AS first_date,
        MAX(date) AS last_date,
        SUM(units_sold) AS total_units,
        COUNT(*) FILTER (
            WHERE sell_price IS NULL
        ) AS missing_prices
    FROM read_parquet('{OUTPUT_FILE}')
""").fetchone()

print("\nDATASET VALIDATION")
print("-" * 50)
print(f"Total records: {result[0]:,}")
print(f"Unique sales keys: {result[1]:,}")
print(f"Unique products: {result[2]:,}")
print(f"Unique stores: {result[3]:,}")
print(f"First date: {result[4]}")
print(f"Last date: {result[5]}")
print(f"Total units sold: {result[6]:,}")
print(f"Missing prices: {result[7]:,}")

missing_price_query = f"""
    SELECT
        year,
        COUNT(*) AS total_records,
        COUNT(*) FILTER (
            WHERE sell_price IS NULL
        ) AS missing_prices,
        ROUND(
            100.0 * COUNT(*) FILTER (
                WHERE sell_price IS NULL
            ) / COUNT(*),
            2
        ) AS missing_percentage
    FROM read_parquet('{OUTPUT_FILE}')
    GROUP BY year
    ORDER BY year
"""

print("\nMISSING PRICE ANALYSIS")
print("-" * 50)

for row in connection.execute(missing_price_query).fetchall():
    print(
        f"Year: {row[0]} | "
        f"Records: {row[1]:,} | "
        f"Missing: {row[2]:,} | "
        f"Missing %: {row[3]}%"
    )

product_history_query = f"""
    WITH product_history AS (
        SELECT
            item_id,
            store_id,
            date,
            sell_price,
            MIN(date) FILTER (
                WHERE sell_price IS NOT NULL
            ) OVER (
                PARTITION BY item_id, store_id
            ) AS first_priced_date,
            MAX(date) FILTER (
                WHERE sell_price IS NOT NULL
            ) OVER (
                PARTITION BY item_id, store_id
            ) AS last_priced_date
        FROM read_parquet('{OUTPUT_FILE}')
    )
    SELECT
        COUNT(DISTINCT (item_id, store_id)) AS product_store_pairs,
        COUNT(*) FILTER (
            WHERE sell_price IS NULL
        ) AS missing_price_records,
        COUNT(*) FILTER (
            WHERE sell_price IS NULL
            AND date BETWEEN first_priced_date AND last_priced_date
        ) AS missing_inside_price_history,
        COUNT(DISTINCT (item_id, store_id)) FILTER (
            WHERE first_priced_date IS NULL
        ) AS pairs_without_any_price
    FROM product_history
"""

result = connection.execute(product_history_query).fetchone()

print("\nFULL DATASET PRICE VALIDATION")
print("-" * 50)
print(f"Product/store pairs checked: {result[0]:,}")
print(f"Missing price records: {result[1]:,}")
print(f"Missing inside price history: {result[2]:,}")
print(f"Product/store pairs without any price: {result[3]:,}")

connection.close()
