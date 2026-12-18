"""
Safe snippet for basic pandas cleaning. Copy and adapt for your dataset.
Run: python pandas_clean.py [path/to/data.csv]  (ensure pandas is installed)

Exits with code 1 and a message on stderr if the input can't be read or is empty.
"""
import sys
from pathlib import Path

try:
    import pandas as pd
except ImportError:
    print("Error: pandas is not installed. Run: pip install pandas", file=sys.stderr)
    sys.exit(1)


def fail(message: str) -> None:
    """Print a readable error to stderr and stop with a non-zero exit code."""
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data.csv")

# Defensive checks before any processing
if not path.exists():
    fail(f"input file '{path.name}' was not found. Pass the CSV path as the first argument.")
if path.stat().st_size == 0:
    fail(f"input file '{path.name}' is empty.")

# Load (adjust kwargs as needed). Each failure mode gets its own message.
try:
    df = pd.read_csv(path)  # or read_json, read_excel
except pd.errors.EmptyDataError:
    fail(f"'{path.name}' has no columns to read.")
except pd.errors.ParserError:
    fail(f"'{path.name}' is not a valid CSV (check delimiters and quoting).")
except UnicodeDecodeError:
    fail(f"'{path.name}' is not UTF-8 encoded. Re-save it as UTF-8 or pass encoding=... to read_csv.")
except PermissionError:
    fail(f"no permission to read '{path.name}'.")

if df.empty:
    fail(f"'{path.name}' has headers but no rows.")

print("df_shape", df.shape)
print("df_dtypes", df.dtypes)

# Drop fully null columns
df = df.dropna(axis=1, how="all")
print("df_shape_after_drop_all_null_cols", df.shape)

# Fill or drop nulls in key columns (customise columns)
# df = df.dropna(subset=["required_col"])
# df["optional_col"] = df["optional_col"].fillna(0)

# Normalise column names (optional)
df.columns = df.columns.astype(str).str.strip().str.lower().str.replace(" ", "_")
print("df_columns", list(df.columns))

# Deduplicate (optional)
before = len(df)
df = df.drop_duplicates()
print("rows_dropped_duplicates", before - len(df))

# Sample output
print("df_head", df.head())
