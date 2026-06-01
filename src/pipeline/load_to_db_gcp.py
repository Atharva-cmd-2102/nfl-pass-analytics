"""
Load games and plays only - sufficient for assignment demo
"""

import os
import urllib.parse
from pathlib import Path

import pandas as pd
import psycopg2
from sqlalchemy import create_engine

# ============================================
# GCP CLOUD SQL CONNECTION
# ============================================
DB_CONFIG = {
    'host': '34.29.49.15',
    'database': 'nfl_analytics',
    'user': 'postgres',
    'password': os.environ['GCP_DB_PASSWORD'],
    'port': 5432
}

encoded_password = urllib.parse.quote_plus(DB_CONFIG['password'])
DB_URL = f"postgresql://{DB_CONFIG['user']}:{encoded_password}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"

SUPP_DATA = Path(__file__).parents[2] / "data" / "raw" / "supplementary_data.csv"

def create_tables():
    """Create games and plays tables only"""
    print("Creating tables...")
    
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    # Drop if exist
    cur.execute("DROP TABLE IF EXISTS plays CASCADE;")
    cur.execute("DROP TABLE IF EXISTS games CASCADE;")
    
    # Create games
    cur.execute("""
        CREATE TABLE games (
            game_id INTEGER PRIMARY KEY,
            season INTEGER,
            week INTEGER,
            game_date TEXT,
            game_time_eastern TEXT,
            home_team_abbr TEXT,
            visitor_team_abbr TEXT
        );
    """)
    
    # Create plays
    cur.execute("""
        CREATE TABLE plays (
            game_id INTEGER,
            play_id INTEGER,
            play_description TEXT,
            quarter INTEGER,
            down INTEGER,
            yards_to_go INTEGER,
            possession_team TEXT,
            defensive_team TEXT,
            pass_result TEXT,
            yards_gained INTEGER,
            offense_formation TEXT,
            defenders_in_the_box INTEGER,
            pass_length REAL,
            PRIMARY KEY (game_id, play_id),
            FOREIGN KEY (game_id) REFERENCES games(game_id)
        );
    """)
    
    # Create indexes
    cur.execute("CREATE INDEX idx_plays_game ON plays(game_id);")
    cur.execute("CREATE INDEX idx_plays_result ON plays(pass_result);")
    
    conn.commit()
    cur.close()
    conn.close()
    print("✓ Tables created!")

def load_data():
    """Load games and plays"""
    print(f"\nLoading from {SUPP_DATA}...")
    df = pd.read_csv(SUPP_DATA, low_memory=False)
    
    # Extract games
    print("Loading games...")
    games = df[['game_id', 'season', 'week', 'game_date', 'game_time_eastern', 
                'home_team_abbr', 'visitor_team_abbr']].drop_duplicates()
    
    engine = create_engine(DB_URL)
    games.to_sql('games', engine, if_exists='append', index=False, chunksize=500)
    print(f"✓ Loaded {len(games)} games")
    
    # Extract plays
    print("Loading plays...")
    plays = df[['game_id', 'play_id', 'play_description', 'quarter', 'down', 
                'yards_to_go', 'possession_team', 'defensive_team', 'pass_result',
                'yards_gained', 'offense_formation', 'defenders_in_the_box', 
                'pass_length']].drop_duplicates()
    
    plays.to_sql('plays', engine, if_exists='append', index=False, chunksize=500)
    print(f"✓ Loaded {len(plays)} plays")
    
    engine.dispose()

def verify():
    """Verify data"""
    print("\nVerifying...")
    engine = create_engine(DB_URL)
    
    games_count = pd.read_sql("SELECT COUNT(*) as count FROM games", engine).iloc[0]['count']
    plays_count = pd.read_sql("SELECT COUNT(*) as count FROM plays", engine).iloc[0]['count']
    
    print(f"games: {games_count:,} records")
    print(f"plays: {plays_count:,} records")
    
    # Show sample
    print("\nSample plays:")
    sample = pd.read_sql("SELECT * FROM plays LIMIT 3", engine)
    print(sample[['game_id', 'play_id', 'pass_result', 'yards_gained']])
    
    engine.dispose()

def main():
    print("="*60)
    print("LOADING GAMES & PLAYS TO GCP")
    print("="*60)
    
    try:
        create_tables()
        load_data()
        verify()
        
        print("\n" + "="*60)
        print("✓ SUCCESS! Data loaded to GCP Cloud SQL")
        print("="*60)
        print("\nYou can now:")
        print("1. Run queries on both local and GCP")
        print("2. Compare performance")
        print("3. Write your report")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()