import sqlite3
import pandas as pd
import os

db_path = 'marketing.db'
conn = sqlite3.connect(db_path)

# Check tables
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = [t[0] for t in cursor.fetchall()]
print(f"Tables: {tables}")

target = "dataset_table" if "dataset_table" in tables else "marketing_campaigns"
print(f"Inspecting: {target}")

df = pd.read_sql(f"SELECT * FROM {target} LIMIT 20", conn)
print("\n--- DTYPES ---")
print(df.dtypes)

print("\n--- SAMPLE DATA ---")
print(df.head())

num_cols = df.select_dtypes(include=['number']).columns.tolist()
cat_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()

print("\n--- DETECTION ---")
print(f"Numeric Columns: {num_cols}")
print(f"Categorical Columns: {cat_cols}")

conn.close()
