"""
Load large CSV files using PostgreSQL COPY command
Much faster than batch inserts
"""

import io
import os
from pathlib import Path

import pandas as pd
import psycopg2

DB_CONFIG = {
    'host': '34.29.49.15',
    'database': 'nfl_analytics',
    'user': 'postgres',
    'password': os.environ['GCP_DB_PASSWORD'],
    'port': 5432
}

_DATA_DIR = Path(__file__).parents[2] / "data" / "processed"
SEPARATION_FILE = _DATA_DIR / "separation_clean_for_gcs.csv"
REACTION_FILE = _DATA_DIR / "all_weeks_reaction_time.csv"

def load_with_copy(csv_file, table_name):
    """Use PostgreSQL COPY command - fastest method"""
    print(f"\nLoading {csv_file} to {table_name}...")
    
    # Read CSV
    df = pd.read_csv(csv_file)
    print(f"  Rows in CSV: {len(df):,}")
    
    # Create in-memory CSV
    output = io.StringIO()
    df.to_csv(output, sep='\t', header=False, index=False)
    output.seek(0)
    
    # Connect and COPY
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    try:
        # Use COPY command - super fast!
        cur.copy_from(output, table_name, sep='\t', null='')
        conn.commit()
        
        # Verify
        cur.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = cur.fetchone()[0]
        print(f"  ✓ Loaded {count:,} rows to {table_name}")
        
    except Exception as e:
        print(f"  ❌ Error: {e}")
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

def load_reaction_metrics():
    """Load reaction metrics with proper column mapping"""
    print(f"\nPreparing reaction metrics...")
    
    df = pd.read_csv(REACTION_FILE)
    print(f"  Original columns: {list(df.columns)}")
    print(f"  Rows: {len(df):,}")
    
    # Select and reorder columns to match table
    df_clean = df[['game_id', 'play_id', 'defender_name', 'baseline_speed', 
                    'reaction_time', 'reaction_frame']].copy()
    
    # Ensure proper types
    df_clean['game_id'] = df_clean['game_id'].astype('Int64')
    df_clean['play_id'] = df_clean['play_id'].astype('Int64')
    
    # Create in-memory CSV
    output = io.StringIO()
    df_clean.to_csv(output, sep='\t', header=False, index=False)
    output.seek(0)
    
    # Load with COPY
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    try:
        cur.copy_from(output, 'reaction_metrics', sep='\t', null='')
        conn.commit()
        
        cur.execute("SELECT COUNT(*) FROM reaction_metrics")
        count = cur.fetchone()[0]
        print(f"  ✓ Loaded {count:,} rows to reaction_metrics")
        
    except Exception as e:
        print(f"  ❌ Error: {e}")
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

def verify_all():
    """Verify all data"""
    print("\n" + "="*60)
    print("FINAL VERIFICATION")
    print("="*60)
    
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    tables = ['games', 'plays', 'separation_metrics', 'reaction_metrics']
    for table in tables:
        cur.execute(f"SELECT COUNT(*) FROM {table}")
        count = cur.fetchone()[0]
        print(f"{table}: {count:,} records")
    
    cur.close()
    conn.close()

def main():
    print("="*60)
    print("LOADING METRICS USING POSTGRESQL COPY")
    print("="*60)
    
    try:
        # Load separation metrics
        load_with_copy(SEPARATION_FILE, 'separation_metrics')
        
        # Load reaction metrics
        load_reaction_metrics()
        
        # Verify
        verify_all()
        
        print("\n" + "="*60)
        print("✓✓✓ SUCCESS! All data loaded to GCP!")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ FAILED: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()