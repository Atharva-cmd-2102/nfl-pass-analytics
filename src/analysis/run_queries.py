"""
Run SQL queries and display results
"""

import os

import pandas as pd
from sqlalchemy import create_engine

DB_CONFIG = {
    'host': 'localhost',
    'database': 'nfl_analytics',
    'user': 'postgres',
    'password': os.environ['LOCAL_DB_PASSWORD'],
    'port': 5432
}

QUERIES_PATH = "../../sql/advanced_sql_queries.sql"

DB_URL = f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"

def run_queries():
    print("Connecting to database...")
    
    # Use SQLAlchemy engine
    engine = create_engine(DB_URL)
    
    print("Reading queries...")
    # Read all queries
    with open(QUERIES_PATH, 'r') as f:
        queries = f.read()
    
    # Split queries manually by looking for semicolons at end of lines
    query_list = []
    current_query = []
    
    for line in queries.split('\n'):
        if line.strip().startswith('--') and not current_query:
            continue  # Skip comment-only lines
        current_query.append(line)
        if line.strip().endswith(';'):
            query_list.append('\n'.join(current_query))
            current_query = []
    
    print(f"Found {len(query_list)} queries\n")
    
    # Run each query
    for i, query in enumerate(query_list, 1):
        try:
            print(f"{'='*60}")
            print(f"Query {i}:")
            print(f"{'='*60}")
            
            # Now uses SQLAlchemy engine - no more warning!
            result = pd.read_sql_query(query, engine)
            print(result.to_string(index=False))
            print()
        except Exception as e:
            print(f"ERROR in Query {i}: {e}\n")
    
    engine.dispose()
    print("Done!")

if __name__ == "__main__":
    run_queries()