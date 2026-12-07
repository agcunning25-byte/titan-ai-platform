
from pathlib import Path

import pandas as pd


DATA_DIR = Path("data/raw/m5")

files = [
    "calendar.csv",
    "sales_train_validation.csv",
    "sales_train_evaluation.csv",
    "sell_prices.csv",
    "sample_submission.csv",
]

for filename in files:
    file_path = DATA_DIR / filename

    print("\n" + "=" * 60)
    print(f"FILE: {filename}")
    print("=" * 60)

    df = pd.read_csv(file_path, nrows=5)

    print(f"Columns: {len(df.columns):,}")
    print(f"Sample rows: {len(df):,}")
    print(f"Memory usage: {df.memory_usage(deep=True).sum() / 1024:.2f} KB")

    print("\nFirst 10 columns:")
    print(df.columns[:10].tolist())

    print("\nLast 5 columns:")
    print(df.columns[-5:].tolist())

    print("\nSample records:")
    print(df.iloc[:, :10].head(3).to_string(index=False))
