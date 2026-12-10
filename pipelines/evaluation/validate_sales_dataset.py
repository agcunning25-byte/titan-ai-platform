
"""
TITAN - M5 Sales Dataset Validation and Exploratory Data Analysis

PURPOSE
-------
Validate the transformed M5 dataset and investigate historical
sales behavior, product assortment, and recorded price coverage.

ANALYSIS SECTIONS
-----------------
1. Environment setup and configuration
2. Dataset structure and quality validation
3. Sales distribution analysis
4. Product assortment analysis
5. Weekly category sales and price coverage
6. Historical price-coverage investigation
7. First observed sales vs. first recorded price
8. Visualization of weekly category price coverage

DATA SOURCES
------------
- Transformed sales: data/processed/m5/sales_full.parquet
- Original prices:   data/raw/m5/sell_prices.csv
- Calendar:          data/raw/m5/calendar.csv

IMPORTANT DATA LIMITATION
-------------------------
Recorded price coverage is not equivalent to confirmed physical
store inventory or assortment. Missing prices do not necessarily
indicate that a product was unavailable in a store.
"""

# ==================================================
# 1. ENVIRONMENT SETUP AND CONFIGURATION
# ==================================================

from pathlib import Path

import duckdb
import matplotlib.pyplot as plt


# Define source file locations.
DATASET_FILE = Path("data/processed/m5/sales_full.parquet")
PRICE_FILE = Path("data/raw/m5/sell_prices.csv")
CALENDAR_FILE = Path("data/raw/m5/calendar.csv")

# Validate that all required files exist before analysis.
for file_path in [DATASET_FILE, PRICE_FILE, CALENDAR_FILE]:
    if not file_path.exists():
        raise FileNotFoundError(f"Required file not found: {file_path}")

# Establish a DuckDB connection.
# DuckDB queries the Parquet and CSV files directly.
connection = duckdb.connect()


try:

    # ==================================================
    # 2. DATASET STRUCTURE AND QUALITY VALIDATION
    # ==================================================

    # --------------------------------------------------
    # 2.1 Inspect dataset schema
    # --------------------------------------------------
    # Identify available columns and data types.
    # Confirm the transformed dataset has the expected structure.

    schema = connection.execute(f"""
        DESCRIBE
        SELECT *
        FROM read_parquet('{DATASET_FILE.as_posix()}')
    """).fetchall()

    print("\nDATASET SCHEMA")
    print("-" * 60)

    for column in schema:
        print(f"{column[0]:<25} {column[1]}")

    # --------------------------------------------------
    # 2.2 Basic dataset integrity
    # --------------------------------------------------
    # Establish the total number of records in the dataset.

    total_records = connection.execute(f"""
        SELECT COUNT(*)
        FROM read_parquet('{DATASET_FILE.as_posix()}')
    """).fetchone()[0]

    print("\nBASIC DATASET VALIDATION")
    print("-" * 60)
    print(f"Total records: {total_records:,}")

    # --------------------------------------------------
    # 2.3 Column-by-column NULL analysis
    # --------------------------------------------------
    # Identify missing values across every column.
    #
    # Missing event fields may indicate that no event
    # was recorded. Missing prices indicate no matching
    # recorded price, not necessarily unavailable inventory.

    null_count_query = f"""
        SELECT
            {", ".join(
                f'COUNT(*) FILTER (WHERE "{column[0]}" IS NULL) AS "{column[0]}"'
                for column in schema
            )}
        FROM read_parquet('{DATASET_FILE.as_posix()}')
    """

    null_counts = connection.execute(null_count_query).fetchone()

    print("\nCOLUMN NULL ANALYSIS")
    print("-" * 60)

    for column, null_count in zip(schema, null_counts):
        column_name = column[0]
        null_percentage = (null_count / total_records) * 100

        print(
            f"{column_name:<25} "
            f"{null_count:>12,} "
            f"({null_percentage:>6.2f}%)"
        )


    # ==================================================
    # 3. SALES DISTRIBUTION ANALYSIS
    # ==================================================

    # --------------------------------------------------
    # 3.1 Overall sales distribution
    # --------------------------------------------------
    # Examine overall daily product/store sales behavior.
    #
    # Metrics include zero-sales frequency, positive-sales
    # frequency, minimum, maximum, mean, median, and standard
    # deviation.
    #
    # Why:
    # Understand demand sparsity and variability before
    # selecting forecasting approaches.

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
        FROM read_parquet('{DATASET_FILE.as_posix()}')
    """

    sales_result = connection.execute(
        sales_distribution_query
    ).fetchone()

    print("\nOVERALL SALES DISTRIBUTION")
    print("-" * 60)
    print(f"Total records:          {sales_result[0]:,}")
    print(f"Zero-sales records:     {sales_result[1]:,}")
    print(f"Positive-sales records: {sales_result[2]:,}")
    print(f"Zero-sales percentage: {sales_result[3]}%")
    print(f"Minimum units:          {sales_result[4]:,}")
    print(f"Maximum units:          {sales_result[5]:,}")
    print(f"Average units:          {sales_result[6]}")
    print(f"Standard deviation:     {sales_result[7]}")
    print(f"Median units:           {sales_result[8]}")

    # --------------------------------------------------
    # 3.2 Sales distribution by category
    # --------------------------------------------------
    # Compare sales volume and zero-sales frequency across
    # FOODS, HOUSEHOLD, and HOBBIES.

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
        FROM read_parquet('{DATASET_FILE.as_posix()}')
        GROUP BY cat_id
        ORDER BY total_units DESC
    """

    category_results = connection.execute(
        category_query
    ).fetchall()

    print("\nSALES DISTRIBUTION BY CATEGORY")
    print("-" * 60)

    for row in category_results:
        print(
            f"{row[0]:<12} "
            f"Units: {row[4]:>12,} | "
            f"Zero sales: {row[3]:>6.2f}% | "
            f"Average: {row[5]:>5} | "
            f"Median: {row[6]:>3} | "
            f"Maximum: {row[7]:,}"
        )

    # --------------------------------------------------
    # 3.3 Sales distribution by store
    # --------------------------------------------------
    # Compare historical sales behavior across individual
    # stores and their associated states.
    #
    # Note:
    # Total units are cumulative over the historical period.
    # They do not account for store size or other factors.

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
        FROM read_parquet('{DATASET_FILE.as_posix()}')
        GROUP BY state_id, store_id
        ORDER BY total_units DESC
    """

    store_results = connection.execute(
        store_query
    ).fetchall()

    print("\nSALES DISTRIBUTION BY STORE")
    print("-" * 60)

    for row in store_results:
        print(
            f"{row[1]:<8} ({row[0]}) | "
            f"Units: {row[5]:>12,} | "
            f"Zero sales: {row[4]:>6.2f}% | "
            f"Average: {row[6]:>5} | "
            f"Median: {row[7]:>3}"
        )

    # --------------------------------------------------
    # 3.4 Sales distribution by state
    # --------------------------------------------------
    # Compare aggregate sales behavior across CA, TX, and WI.
    #
    # Note:
    # These are descriptive comparisons, not evidence
    # that geography causes sales differences.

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
        FROM read_parquet('{DATASET_FILE.as_posix()}')
        GROUP BY state_id
        ORDER BY total_units DESC
    """

    state_results = connection.execute(
        state_query
    ).fetchall()

    print("\nSALES DISTRIBUTION BY STATE")
    print("-" * 60)

    for row in state_results:
        print(
            f"{row[0]:<5} | "
            f"Stores: {row[1]} | "
            f"Units: {row[5]:>12,} | "
            f"Zero sales: {row[4]:>6.2f}% | "
            f"Average: {row[6]:>5}"
        )


    # ==================================================
    # 4. PRODUCT ASSORTMENT ANALYSIS
    # ==================================================

    # --------------------------------------------------
    # 4.1 Historical product assortment by store
    # --------------------------------------------------
    # Count distinct products appearing in each store's
    # historical sales dataset.
    #
    # Determine whether stores have different historical
    # product populations.
    #
    # Important:
    # Historical presence does not prove a product was
    # physically stocked every week.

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
        FROM read_parquet('{DATASET_FILE.as_posix()}')
        GROUP BY state_id, store_id
        ORDER BY store_id
    """

    assortment_results = connection.execute(
        assortment_query
    ).fetchall()

    print("\nHISTORICAL PRODUCT ASSORTMENT BY STORE")
    print("-" * 60)

    for row in assortment_results:
        print(
            f"{row[1]:<8} ({row[0]}) | "
            f"Catalog: {row[2]:,} | "
            f"Ever sold: {row[3]:,} | "
            f"Ever priced: {row[4]:,} | "
            f"Departments: {row[5]} | "
            f"Categories: {row[6]}"
        )

    # --------------------------------------------------
    # 4.2 Weekly recorded price coverage by store
    # --------------------------------------------------
    # Count distinct products with a recorded price
    # for each store and week.
    #
    # Why:
    # Investigate how recorded price coverage varies
    # across stores and historical weeks.
    #
    # Important:
    # This is a price-record coverage metric, not
    # confirmed physical store assortment.

    weekly_assortment_query = f"""
        WITH weekly_counts AS (
            SELECT
                state_id,
                store_id,
                wm_yr_wk,
                COUNT(DISTINCT item_id) FILTER (
                    WHERE sell_price IS NOT NULL
                ) AS priced_products
            FROM read_parquet('{DATASET_FILE.as_posix()}')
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

    print("\nWEEKLY RECORDED PRICE COVERAGE BY STORE")
    print("-" * 60)

    for row in weekly_results:
        print(
            f"{row[1]:<8} ({row[0]}) | "
            f"Weeks: {row[2]} | "
            f"Min: {row[3]:,} | "
            f"Max: {row[4]:,} | "
            f"Average: {row[5]:,.1f} | "
            f"Median: {row[6]:,.1f}"
        )

    # --------------------------------------------------
    # 4.3 Weekly recorded price coverage by category
    # --------------------------------------------------
    # Compare weekly priced-product counts within each
    # store and retail category.

    category_assortment_query = f"""
        SELECT
            state_id,
            store_id,
            cat_id,
            COUNT(DISTINCT wm_yr_wk) AS weeks_observed,
            ROUND(AVG(weekly_products), 1) AS average_products,
            MIN(weekly_products) AS minimum_products,
            MAX(weekly_products) AS maximum_products
        FROM (
            SELECT
                state_id,
                store_id,
                cat_id,
                wm_yr_wk,
                COUNT(DISTINCT item_id) AS weekly_products
            FROM read_parquet('{DATASET_FILE.as_posix()}')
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

    print("\nWEEKLY PRICE COVERAGE BY STORE AND CATEGORY")
    print("-" * 60)

    for row in category_assortment_results:
        print(
            f"{row[1]:<8} ({row[0]}) | "
            f"{row[2]:<10} | "
            f"Average: {row[4]:>7,.1f} | "
            f"Min: {row[5]:,} | "
            f"Max: {row[6]:,}"
        )


    # ==================================================
    # 5. WEEKLY CATEGORY SALES AND PRICE COVERAGE
    # ==================================================

    # --------------------------------------------------
    # 5.1 Combine weekly sales and priced assortment
    # --------------------------------------------------
    # Aggregate sales and recorded priced-product counts
    # independently at store/category/week grain.
    #
    # FULL OUTER JOIN retains unmatched combinations.
    #
    # The record_source field identifies whether a
    # combination appears in both datasets or only one.

    weekly_category_sales_analysis_query = f"""
        WITH weekly_sales AS (
            SELECT
                store_id,
                cat_id,
                wm_yr_wk,
                SUM(units_sold) AS total_weekly_cat_sales
            FROM read_parquet('{DATASET_FILE.as_posix()}')
            GROUP BY store_id, cat_id, wm_yr_wk
        ),

        weekly_assortment AS (
            SELECT
                store_id,
                cat_id,
                wm_yr_wk,
                COUNT(DISTINCT item_id) AS weekly_cat_assortment
            FROM read_parquet('{DATASET_FILE.as_posix()}')
            WHERE sell_price IS NOT NULL
            GROUP BY store_id, cat_id, wm_yr_wk
        )

        SELECT
            COALESCE(s.store_id, a.store_id) AS store_id,
            COALESCE(s.cat_id, a.cat_id) AS cat_id,
            COALESCE(s.wm_yr_wk, a.wm_yr_wk) AS wm_yr_wk,
            s.total_weekly_cat_sales,
            a.weekly_cat_assortment,
            CASE
                WHEN s.store_id IS NOT NULL
                    AND a.store_id IS NOT NULL THEN 'both'
                WHEN s.store_id IS NOT NULL THEN 'sales_only'
                ELSE 'assortment_only'
            END AS record_source
        FROM weekly_sales s
        FULL OUTER JOIN weekly_assortment a
            ON s.store_id = a.store_id
            AND s.cat_id = a.cat_id
            AND s.wm_yr_wk = a.wm_yr_wk
        ORDER BY
            COALESCE(s.store_id, a.store_id),
            COALESCE(s.cat_id, a.cat_id),
            COALESCE(s.wm_yr_wk, a.wm_yr_wk)
    """

    weekly_category_results = connection.execute(
        weekly_category_sales_analysis_query
    ).fetchdf()

    print("\nWEEKLY CATEGORY SALES AND PRICE COVERAGE")
    print("-" * 60)
    print(f"Total weekly observations: {len(weekly_category_results):,}")

    print("\nRecord source counts:")
    print(
        weekly_category_results["record_source"]
        .value_counts(dropna=False)
        .to_string()
    )

    print("\nMissing-value counts:")
    print(
        weekly_category_results[
            ["total_weekly_cat_sales", "weekly_cat_assortment"]
        ].isnull().sum().to_string()
    )


    # ==================================================
    # 6. HISTORICAL PRICE-COVERAGE INVESTIGATION
    # ==================================================

    # --------------------------------------------------
    # 6.1 First and last recorded price weeks
    # --------------------------------------------------
    # Identify the first and last recorded price week for
    # each product/store combination.
    #
    # Why:
    # Investigate whether staggered price-history starts
    # contribute to apparent growth in weekly price coverage.
    #
    # This does not establish physical product introduction
    # or discontinuation dates.

    price_history_query = f"""
        SELECT
            store_id,
            item_id,
            MIN(wm_yr_wk) AS first_recorded_price_week,
            MAX(wm_yr_wk) AS last_recorded_price_week,
            COUNT(*) AS weeks_with_price_records
        FROM read_csv_auto('{PRICE_FILE.as_posix()}')
        GROUP BY
            store_id,
            item_id
        ORDER BY first_recorded_price_week
    """

    price_history_results = connection.execute(
        price_history_query
    ).fetchdf()

    print("\nPRICE HISTORY VALIDATION")
    print("-" * 60)
    print(f"Product/store combinations: {len(price_history_results):,}")
    print(
        "Unique combinations:",
        price_history_results[
            ["store_id", "item_id"]
        ].drop_duplicates().shape[0]
    )

    # --------------------------------------------------
    # 6.2 Distribution of price-history start weeks
    # --------------------------------------------------
    # Count product/store combinations by their first
    # recorded price week.
    #
    # Calculate cumulative starts and cumulative percentage
    # to understand how price-history coverage accumulated.

    start_week_distribution = (
        price_history_results
        .groupby("first_recorded_price_week")
        .size()
        .reset_index(name="products_started")
        .sort_values("first_recorded_price_week")
    )

    start_week_distribution["cumulative_products"] = (
        start_week_distribution["products_started"].cumsum()
    )

    start_week_distribution["cumulative_pct"] = (
        start_week_distribution["cumulative_products"]
        / len(price_history_results) * 100
    )

    print("\nPRICE HISTORY START-WEEK SUMMARY")
    print("-" * 60)
    print(f"Total combinations: {len(price_history_results):,}")
    print(
        "First start week:",
        start_week_distribution["first_recorded_price_week"].min()
    )
    print(
        "Last start week:",
        start_week_distribution["first_recorded_price_week"].max()
    )

    # Display selected year-end cumulative percentages.
    # Note: 2013 uses week 53 in the M5 week identifier.

    year_end_weeks = [11152, 11252, 11353, 11452, 11552]

    year_end_summary = start_week_distribution[
        start_week_distribution["first_recorded_price_week"].isin(
            year_end_weeks
        )
    ][
        [
            "first_recorded_price_week",
            "cumulative_products",
            "cumulative_pct"
        ]
    ]

    print("\nCUMULATIVE PRICE-HISTORY STARTS")
    print(year_end_summary.to_string(index=False))


    # ==================================================
    # 7. FIRST OBSERVED SALES VS. FIRST RECORDED PRICE
    # ==================================================

    # --------------------------------------------------
    # 7.1 First observed positive-sales week
    # --------------------------------------------------
    # Identify the first week each product/store
    # combination recorded positive unit sales.
    #
    # Positive sales are required because a zero-sales
    # observation does not establish active demand.
    #
    # This is the first observed positive-sales week,
    # not necessarily the true product introduction date.

    sales_start_query = f"""
        SELECT
            store_id,
            item_id,
            MIN(wm_yr_wk) AS first_sales_week
        FROM read_parquet('{DATASET_FILE.as_posix()}')
        WHERE units_sold > 0
        GROUP BY
            store_id,
            item_id
    """

    sales_start_results = connection.execute(
        sales_start_query
    ).fetchdf()

    print("\nFIRST OBSERVED SALES VALIDATION")
    print("-" * 60)
    print(f"Sales start records: {len(sales_start_results):,}")

    print(
        "Unique product/store combinations:",
        sales_start_results[
            ["store_id", "item_id"]
        ].drop_duplicates().shape[0]
    )

    # --------------------------------------------------
    # 7.2 Create calendar week-to-date mapping
    # --------------------------------------------------
    # M5 wm_yr_wk values are encoded identifiers, not
    # continuous numeric week counters.
    #
    # Therefore, subtracting two wm_yr_wk values does not
    # reliably calculate elapsed weeks across year boundaries.
    #
    # Map each week identifier to its actual calendar date
    # so that elapsed time can be calculated correctly.

    calendar_week_map = connection.execute(f"""
        SELECT
            wm_yr_wk,
            MIN(CAST(date AS DATE)) AS week_start_date
        FROM read_csv_auto('{CALENDAR_FILE.as_posix()}')
        GROUP BY wm_yr_wk
    """).fetchdf()

    # --------------------------------------------------
    # 7.3 Join first sales and first price-history dates
    # --------------------------------------------------
    # Join on store and item to compare matching
    # product/store combinations.
    #
    # Validate one-to-one relationships to prevent
    # accidental duplication during the merge.

    start_comparison = sales_start_results.merge(
        price_history_results,
        on=["store_id", "item_id"],
        how="inner",
        validate="one_to_one"
    )

    # Attach the actual calendar date for first observed sales.
    start_comparison = start_comparison.merge(
        calendar_week_map,
        left_on="first_sales_week",
        right_on="wm_yr_wk",
        how="left",
        validate="many_to_one"
    ).rename(
        columns={"week_start_date": "first_sales_date"}
    )

    start_comparison = start_comparison.drop(columns="wm_yr_wk")

    # Attach the actual calendar date for first recorded price.
    start_comparison = start_comparison.merge(
        calendar_week_map,
        left_on="first_recorded_price_week",
        right_on="wm_yr_wk",
        how="left",
        validate="many_to_one"
    ).rename(
        columns={"week_start_date": "first_price_date"}
    )

    start_comparison = start_comparison.drop(columns="wm_yr_wk")

    # Confirm that all matched records have calendar dates.
    if start_comparison[
        ["first_sales_date", "first_price_date"]
    ].isnull().any().any():
        raise ValueError("One or more week identifiers lack calendar dates.")

    # --------------------------------------------------
    # 7.4 Calculate elapsed days between start dates
    # --------------------------------------------------
    # Positive difference:
    # Sales were observed before the first recorded price.
    #
    # Zero difference:
    # Sales and price history began on the same date.
    #
    # Negative difference:
    # Price history began before positive sales were observed.

    start_comparison["days_difference"] = (
        start_comparison["first_price_date"]
        - start_comparison["first_sales_date"]
    ).dt.days

    print("\nFIRST SALES VS. FIRST PRICE-HISTORY COMPARISON")
    print("-" * 60)
    print(f"Matched combinations: {len(start_comparison):,}")

    print("\nDifference in days:")
    print(
        start_comparison["days_difference"]
        .describe()
        .round(1)
        .to_string()
    )

    print("\nComparison categories:")
    comparison_categories = start_comparison[
        "days_difference"
    ].apply(
        lambda value:
            "Sales before price" if value > 0
            else "Same starting date" if value == 0
            else "Price before sales"
    )

    print(comparison_categories.value_counts().to_string())


    # ==================================================
    # 8. VISUALIZATION OF WEEKLY CATEGORY PRICE COVERAGE
    # ==================================================

    # --------------------------------------------------
    # 8.1 Plot weekly price coverage for CA_2
    # --------------------------------------------------
    # Visualize the historical recorded price coverage
    # for each retail category.
    #
    # Why:
    # Compare staircase patterns across categories and
    # investigate whether they share similar behavior.
    #
    # Important:
    # These plots measure recorded price coverage,
    # not confirmed physical store assortment.

    selected_store = "CA_2"
    selected_categories = ["FOODS", "HOUSEHOLD", "HOBBIES"]

    for category in selected_categories:

        category_df = weekly_category_results[
            (weekly_category_results["store_id"] == selected_store)
            & (weekly_category_results["cat_id"] == category)
        ].sort_values("wm_yr_wk")

        print(
            f"\nPlotting {selected_store} - {category}: "
            f"{len(category_df)} weekly observations"
        )

        category_df.plot(
            x="wm_yr_wk",
            y="weekly_cat_assortment",
            kind="line",
            figsize=(12, 6),
            title=(
                f"{selected_store} - {category}: "
                "Weekly Recorded Price Coverage"
            ),
            legend=False
        )

        plt.xlabel("M5 Week")
        plt.ylabel("Products with Recorded Prices")
        plt.grid(True)
        plt.tight_layout()
        plt.show()


finally:

    # Always close the DuckDB connection, including when
    # an error occurs during analysis.
    connection.close()

    print("\nDuckDB connection closed.")
