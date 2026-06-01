"""
Inspect CSV file to find the issue
"""

from pathlib import Path

import pandas as pd

SEPARATION_FILE = Path(__file__).parents[2] / "data" / "processed" / "all_weeks_separation.csv"

print("Reading CSV file...")
df = pd.read_csv(SEPARATION_FILE, nrows=5)

print("\n" + "="*60)
print("COLUMN NAMES:")
print("="*60)
for i, col in enumerate(df.columns):
    print(f"{i}: '{col}' (type: {df[col].dtype})")

print("\n" + "="*60)
print("FIRST 3 ROWS:")
print("="*60)
print(df.head(3))

print("\n" + "="*60)
print("DATA TYPES:")
print("="*60)
print(df.dtypes)

print("\n" + "="*60)
print("CHECK FOR ISSUES:")
print("="*60)

# Check for whitespace in column names
for col in df.columns:
    if col != col.strip():
        print(f"⚠️ Column '{col}' has leading/trailing whitespace")
    if ' ' in col:
        print(f"⚠️ Column '{col}' contains spaces")

# Check game_id column
print(f"\ngame_id column:")
print(f"  Type: {df['game_id'].dtype}")
print(f"  Sample values: {df['game_id'].head(3).tolist()}")
print(f"  Any nulls? {df['game_id'].isnull().any()}")

print("\n" + "="*60)
print("RECOMMENDATION:")
print("="*60)

# Create cleaned CSV
print("\nCreating cleaned CSV with proper column order...")
df_full = pd.read_csv(SEPARATION_FILE)

# Reorder columns to match what GCS expects
df_clean = df_full[['game_id', 'play_id', 'avg_separation', 'min_separation', 
                     'max_separation', 'avg_2nd_defender', 'receiver']].copy()

# Ensure proper types
df_clean['game_id'] = df_clean['game_id'].astype('Int64')
df_clean['play_id'] = df_clean['play_id'].astype('Int64')

output_file = Path(__file__).parents[2] / "data" / "processed" / "separation_clean_for_gcs.csv"
df_clean.to_csv(output_file, index=False)

print(f"✓ Created: {output_file}")
print(f"  Rows: {len(df_clean)}")
print(f"\nUpload this file to GCS instead!")