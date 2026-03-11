import sqlite3
import pandas as pd

db_path = 'marketing.db'
conn = sqlite3.connect(db_path)

print("--- TABLE: dataset_table ---")
try:
    df1 = pd.read_sql("SELECT * FROM dataset_table LIMIT 5", conn)
    print(df1)
except Exception as e:
    print(f"Error reading dataset_table: {e}")

print("\n--- TABLE: marketing_campaigns ---")
try:
    df2 = pd.read_sql("SELECT * FROM marketing_campaigns LIMIT 5", conn)
    print(df2.head())
    print("\nDtypes for marketing_campaigns:")
    print(df2.dtypes)
except Exception as e:
    print(f"Error reading marketing_campaigns: {e}")

conn.close()
