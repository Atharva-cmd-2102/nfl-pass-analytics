"""
Run comparison query on LOCAL PostgreSQL with timing
"""
import os

import pandas as pd
import time
from sqlalchemy import create_engine

DB_CONFIG = {
    'host': 'localhost',
    'database': 'nfl_analytics',
    'user': 'postgres',
    'password': os.environ['LOCAL_DB_PASSWORD'],
    'port': 5432
}

DB_URL = f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"

QUERY = """
SELECT 
    pass_result,
    COUNT(*) as plays,
    ROUND(CAST(AVG(yards_gained) AS numeric), 1) as avg_yards
FROM plays
GROUP BY pass_result
ORDER BY plays DESC;
"""

print("="*60)
print("TESTING LOCAL POSTGRESQL")
print("="*60)

engine = create_engine(DB_URL)

# Warm-up query
pd.read_sql_query("SELECT COUNT(*) FROM plays", engine)

# Timed query
print("\nRunning query...")
start = time.time()
result = pd.read_sql_query(QUERY, engine)
end = time.time()

elapsed = end - start

print(f"\nQuery executed in: {elapsed:.3f} seconds")
print("\nResults:")
print(result.to_string(index=False))

engine.dispose()

print("\n" + "="*60)
print(f"✓ LOCAL POSTGRESQL: {elapsed:.3f} seconds")
print("="*60)