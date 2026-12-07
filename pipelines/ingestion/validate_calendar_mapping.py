
from pathlib import Path

import pandas as pd


DATA_DIR = Path("data/raw/m5")


def main():
    calendar = pd.read_csv(
        DATA_DIR / "calendar.csv",
        usecols=["date", "d", "wm_yr_wk"],
    )

    sales = pd.read_csv(
        DATA_DIR / "sales_train_evaluation.csv",
        nrows=1,
    )

    sales_days = [
        column for column in sales.columns
        if column.startswith("d_")
    ]

    observed_days = set(sales_days)
    calendar_days = set(calendar["d"])

    missing_calendar_days = observed_days - calendar_days
    forecast_days = calendar_days - observed_days

    print("\nCALENDAR MAPPING VALIDATION")
    print("-" * 50)

    print(f"Calendar records: {len(calendar):,}")
    print(f"Observed sales days: {len(observed_days):,}")
    print(f"Calendar days without observed sales: {len(forecast_days):,}")
    print(f"Sales days missing from calendar: {len(missing_calendar_days):,}")

    print(
        "Duplicate calendar day IDs:",
        calendar["d"].duplicated().sum(),
    )

    print(
        "Duplicate calendar dates:",
        calendar["date"].duplicated().sum(),
    )

    print("\nObserved sales date range:")
    observed_calendar = calendar[
        calendar["d"].isin(observed_days)
    ].sort_values("date")

    print(
        f"{observed_calendar['date'].iloc[0]} "
        f"through {observed_calendar['date'].iloc[-1]}"
    )

    print("\nForecast horizon date range:")
    future_calendar = calendar[
        calendar["d"].isin(forecast_days)
    ].sort_values("date")

    print(
        f"{future_calendar['date'].iloc[0]} "
        f"through {future_calendar['date'].iloc[-1]}"
    )

    if missing_calendar_days:
        print("\nMissing day IDs:", sorted(missing_calendar_days))


if __name__ == "__main__":
    main()
