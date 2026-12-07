
from pathlib import Path

import duckdb


# --------------------------------------------------
# Configuration
# --------------------------------------------------

DATASET_FILE = Path("data/processed/m5/sales_full.parquet")

if not DATASET_FILE.exists():
    raise FileNotFoundError(f"Dataset not found: {DATASET_FILE}")


# --------------------------------------------------
# Connect to DuckDB
# --------------------------------------------------

connection = duckdb.connect()

# --------------------------------------------------
# Inspect schema
# --------------------------------------------------

schema = connection.execute(f"""
    DESCRIBE
    SELECT *
    FROM read_parquet('{DATASET_FILE}')
""").fetchall()

print("\nDATASET SCHEMA")
print("-" * 70)

for column in schema:
    column_name = column[0]
    column_type = column[1]

    print(f"{column_name:<25} {column_type}")


# --------------------------------------------------
# Basic file integrity
# --------------------------------------------------

result = connection.execute(f"""
    SELECT COUNT(*)
    FROM read_parquet('{DATASET_FILE}')
""").fetchone()

print("\nBASIC DATASET VALIDATION")
print("-" * 70)
print(f"Total records: {result[0]:,}")


# --------------------------------------------------
# Column-by-column NULL analysis
# --------------------------------------------------

null_count_query = f"""
    SELECT
        {", ".join(
            f'COUNT(*) FILTER (WHERE "{column[0]}" IS NULL) AS "{column[0]}"'
            for column in schema
        )}
    FROM read_parquet('{DATASET_FILE}')
"""

null_counts = connection.execute(null_count_query).fetchone()

print("\nCOLUMN NULL ANALYSIS")
print("-" * 70)

for column, null_count in zip(schema, null_counts):
    column_name = column[0]
    null_percentage = (null_count / result[0]) * 100

    print(
        f"{column_name:<25} "
        f"NULLs: {null_count:>12,} "
        f"({null_percentage:>6.2f}%)"
    )


# --------------------------------------------------
# Sales distribution and zero-sales analysis
# --------------------------------------------------

sales_distribution_query = f"""
    SELECT
        COUNT(*) AS total_records,
        COUNT(*) FILTER (
            WHERE units_sold = 0
        ) AS zero_sales_records,
        COUNT(*) FILTER (
            WHERE units_sold > 0
        ) AS positive_sales_records,
        ROUND(
            100.0 * COUNT(*) FILTER (
                WHERE units_sold = 0
            ) / COUNT(*),
            2
        ) AS zero_sales_percentage,
        MIN(units_sold) AS minimum_units,
        MAX(units_sold) AS maximum_units,
        ROUND(AVG(units_sold), 2) AS average_units,
        ROUND(STDDEV(units_sold), 2) AS sales_std_dev,
        MEDIAN(units_sold) AS median_units
    FROM read_parquet('{DATASET_FILE}')
"""

sales_result = connection.execute(
    sales_distribution_query
).fetchone()

print("\nSALES DISTRIBUTION")
print("-" * 70)
print(f"Total records: {sales_result[0]:,}")
print(f"Zero-sales records: {sales_result[1]:,}")
print(f"Positive-sales records: {sales_result[2]:,}")
print(f"Zero-sales percentage: {sales_result[3]}%")
print(f"Minimum units sold: {sales_result[4]:,}")
print(f"Maximum units sold: {sales_result[5]:,}")
print(f"Average units sold: {sales_result[6]}")
print(f"Sales standard deviation: {sales_result[7]}")
print(f"Median units sold: {sales_result[8]}")



# --------------------------------------------------
# Sales distribution by category
# --------------------------------------------------

category_query = f"""
    SELECT
        cat_id,
        COUNT(*) AS total_records,
        COUNT(*) FILTER (
            WHERE units_sold = 0
        ) AS zero_sales_records,
        ROUND(
            100.0 * COUNT(*) FILTER (
                WHERE units_sold = 0
            ) / COUNT(*),
            2
        ) AS zero_sales_percentage,
        SUM(units_sold) AS total_units,
        ROUND(AVG(units_sold), 2) AS average_units,
        MEDIAN(units_sold) AS median_units,
        MAX(units_sold) AS maximum_units
    FROM read_parquet('{DATASET_FILE}')
    GROUP BY cat_id
    ORDER BY total_units DESC
"""

category_results = connection.execute(
    category_query
).fetchall()

print("\nSALES DISTRIBUTION BY CATEGORY")
print("-" * 90)

for row in category_results:
    print(
        f"Category: {row[0]} | "
        f"Records: {row[1]:,} | "
        f"Zero sales: {row[3]}% | "
        f"Total units: {row[4]:,} | "
        f"Average: {row[5]} | "
        f"Median: {row[6]} | "
        f"Maximum: {row[7]:,}"
    )


# --------------------------------------------------
# Sales distribution by store
# --------------------------------------------------

store_query = f"""
    SELECT
        state_id,
        store_id,
        COUNT(*) AS total_records,
        COUNT(*) FILTER (
            WHERE units_sold = 0
        ) AS zero_sales_records,
        ROUND(
            100.0 * COUNT(*) FILTER (
                WHERE units_sold = 0
            ) / COUNT(*),
            2
        ) AS zero_sales_percentage,
        SUM(units_sold) AS total_units,
        ROUND(AVG(units_sold), 2) AS average_units,
        MEDIAN(units_sold) AS median_units,
        MAX(units_sold) AS maximum_units
    FROM read_parquet('{DATASET_FILE}')
    GROUP BY state_id, store_id
    ORDER BY total_units DESC
"""

store_results = connection.execute(store_query).fetchall()

print("\nSALES DISTRIBUTION BY STORE")
print("-" * 100)

for row in store_results:
    print(
        f"State: {row[0]} | "
        f"Store: {row[1]} | "
        f"Records: {row[2]:,} | "
        f"Zero sales: {row[4]}% | "
        f"Total units: {row[5]:,} | "
        f"Average: {row[6]} | "
        f"Median: {row[7]} | "
        f"Maximum: {row[8]:,}"
    )


# --------------------------------------------------
# Sales distribution by state
# --------------------------------------------------

state_query = f"""
    SELECT
        state_id,
        COUNT(DISTINCT store_id) AS store_count,
        COUNT(*) AS total_records,
        COUNT(*) FILTER (
            WHERE units_sold = 0
        ) AS zero_sales_records,
        ROUND(
            100.0 * COUNT(*) FILTER (
                WHERE units_sold = 0
            ) / COUNT(*),
            2
        ) AS zero_sales_percentage,
        SUM(units_sold) AS total_units,
        ROUND(AVG(units_sold), 2) AS average_units,
        MEDIAN(units_sold) AS median_units,
        MAX(units_sold) AS maximum_units
    FROM read_parquet('{DATASET_FILE}')
    GROUP BY state_id
    ORDER BY total_units DESC
"""

state_results = connection.execute(state_query).fetchall()

print("\nSALES DISTRIBUTION BY STATE")
print("-" * 90)

for row in state_results:
    print(
        f"State: {row[0]} | "
        f"Stores: {row[1]} | "
        f"Records: {row[2]:,} | "
        f"Zero sales: {row[4]}% | "
        f"Total units: {row[5]:,} | "
        f"Average: {row[6]} | "
        f"Median: {row[7]} | "
        f"Maximum: {row[8]:,}"
    )


# --------------------------------------------------
# Product assortment by store
# --------------------------------------------------

assortment_query = f"""
    SELECT
        state_id,
        store_id,

        COUNT(DISTINCT item_id) AS catalog_products,

        COUNT(DISTINCT item_id) FILTER (
            WHERE units_sold > 0
        ) AS products_ever_sold,

        COUNT(DISTINCT item_id) FILTER (
            WHERE sell_price IS NOT NULL
        ) AS products_ever_priced,

        COUNT(DISTINCT dept_id) AS departments,

        COUNT(DISTINCT cat_id) AS categories

    FROM read_parquet('{DATASET_FILE}')
    GROUP BY state_id, store_id
    ORDER BY catalog_products DESC, store_id
"""

assortment_results = connection.execute(
    assortment_query
).fetchall()

print("\nPRODUCT ASSORTMENT BY STORE")
print("-" * 100)

for row in assortment_results:
    print(
        f"State: {row[0]} | "
        f"Store: {row[1]} | "
        f"Catalog products: {row[2]:,} | "
        f"Ever sold: {row[3]:,} | "
        f"Ever priced: {row[4]:,} | "
        f"Departments: {row[5]} | "
        f"Categories: {row[6]}"
    )


# --------------------------------------------------
# Weekly assortment by store
# --------------------------------------------------

weekly_assortment_query = f"""
    WITH weekly_counts AS (
        SELECT
            state_id,
            store_id,
            wm_yr_wk,
            COUNT(DISTINCT item_id) FILTER (
                WHERE sell_price IS NOT NULL
            ) AS priced_products
        FROM read_parquet('{DATASET_FILE}')
        GROUP BY
            state_id,
            store_id,
            wm_yr_wk
    )

    SELECT
        state_id,
        store_id,
        COUNT(*) AS weeks_observed,
        MIN(priced_products) AS minimum_products,
        MAX(priced_products) AS maximum_products,
        ROUND(AVG(priced_products), 1) AS average_products,
        MEDIAN(priced_products) AS median_products,
        ROUND(STDDEV(priced_products), 1) AS std_dev_products

    FROM weekly_counts
    GROUP BY state_id, store_id
    ORDER BY average_products DESC
"""

weekly_results = connection.execute(
    weekly_assortment_query
).fetchall()

print("\nWEEKLY PRICED ASSORTMENT BY STORE")
print("-" * 110)

for row in weekly_results:
    print(
        f"State: {row[0]} | "
        f"Store: {row[1]} | "
        f"Weeks: {row[2]:,} | "
        f"Minimum: {row[3]:,} | "
        f"Maximum: {row[4]:,} | "
        f"Average: {row[5]:,} | "
        f"Median: {row[6]:,} | "
        f"Std Dev: {row[7]:,}"
    )


# --------------------------------------------------
# Weekly assortment by store and category
# --------------------------------------------------

category_assortment_query = f"""
    SELECT
        state_id,
        store_id,
        cat_id,
        COUNT(DISTINCT wm_yr_wk) AS weeks_observed,
        ROUND(
            AVG(weekly_products),
            1
        ) AS average_products,
        MIN(weekly_products) AS minimum_products,
        MAX(weekly_products) AS maximum_products

    FROM (
        SELECT
            state_id,
            store_id,
            cat_id,
            wm_yr_wk,
            COUNT(DISTINCT item_id) AS weekly_products
        FROM read_parquet('{DATASET_FILE}')
        WHERE sell_price IS NOT NULL
        GROUP BY
            state_id,
            store_id,
            cat_id,
            wm_yr_wk
    ) weekly

    GROUP BY state_id, store_id, cat_id
    ORDER BY store_id, cat_id
"""

category_assortment_results = connection.execute(
    category_assortment_query
).fetchall()

print("\nWEEKLY ASSORTMENT BY STORE AND CATEGORY")
print("-" * 100)

for row in category_assortment_results:
    print(
        f"State: {row[0]} | "
        f"Store: {row[1]} | "
        f"Category: {row[2]} | "
        f"Weeks: {row[3]} | "
        f"Average products: {row[4]:,} | "
        f"Minimum: {row[5]:,} | "
        f"Maximum: {row[6]:,}"
    )

connection.close()
