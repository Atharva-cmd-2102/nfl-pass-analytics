
import pandas as pd
import psycopg2
from sqlalchemy import create_engine
import os

# Paths
DB_CONFIG = {
    'host': 'localhost',
    'database': 'nfl_analytics',
    'user': 'postgres',
    'password': os.environ['LOCAL_DB_PASSWORD'],
    'port': 5432
}

DB_URL = f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
SCHEMA_PATH = "../../sql/schema.sql"
SUPP_DATA = "../../data/raw/supplementary_data.csv"
SEP_DATA = "../../data/processed/all_weeks_separation.csv"
REACTION_DATA = "../../data/processed/all_weeks_reaction_time.csv"

def create_database():
    """Create database and tables from schema"""
    print("Creating database...")
    
    # Create connection using psycopg2
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    # Read and execute schema
    with open(SCHEMA_PATH, 'r') as f:
        schema_sql = f.read()
    
    cursor.execute(schema_sql)
    conn.commit()
    cursor.close()
    
    print("Database created")
    return conn

def load_games(engine):
    """Load games table from supplementary data"""
    print("\nLoading games table...")
    
    supp = pd.read_csv(SUPP_DATA, low_memory=False)
    
    games = supp[['game_id', 'season', 'week', 'game_date', 
                  'home_team_abbr', 'visitor_team_abbr']].drop_duplicates()
    
    games.to_sql('games', engine, if_exists='append', index=False)
    
    print(f"✅ Loaded {len(games)} games")


def load_plays(engine):
    """Load plays table from supplementary data"""
    print("\nLoading plays table...")
    
    supp = pd.read_csv(SUPP_DATA, low_memory=False)
    
    plays = supp[['game_id', 'play_id', 'quarter', 'game_clock', 'down', 'yards_to_go',
                  'yardline_side', 'yardline_number',
                  'possession_team', 'defensive_team',
                  'offense_formation', 'receiver_alignment',
                  'route_of_targeted_receiver', 'play_action',
                  'dropback_type', 'dropback_distance',
                  'pass_result', 'pass_length', 'pass_location_type',
                  'defenders_in_the_box', 'team_coverage_man_zone', 'team_coverage_type',
                  'yards_gained', 'expected_points_added',
                  'pre_snap_home_score', 'pre_snap_visitor_score',
                  'play_description']]
    
    plays.to_sql('plays', engine, if_exists='append', index=False)
    
    print(f"✅ Loaded {len(plays)} plays")

def load_separation(engine):
    """Load separation metrics"""
    print("\nLoading separation metrics...")
    
    sep = pd.read_csv(SEP_DATA)
    
    sep.to_sql('separation_metrics', engine, if_exists='append', index=False)
    
    print(f"✅ Loaded {len(sep)} separation records")

def load_reactions(engine):
    """Load reaction time metrics"""
    print("\nLoading reaction time metrics...")
    
    reactions = pd.read_csv(REACTION_DATA)

    reactions.to_sql('reaction_metrics', engine, if_exists='append', index=False)

    print(f"✅ Loaded {len(reactions)} reaction records")

def main():
    print("=" * 50)
    print("Loading Data to PostgreSQL Database")
    print("=" * 50)
    
    # Create database schema
    conn = create_database()
    conn.close()
    
    # Create SQLAlchemy engine for pandas
    engine = create_engine(DB_URL)
    
    # Load all tables
    load_games(engine)
    load_plays(engine)
    load_separation(engine)
    load_reactions(engine)
    
    # Close engine
    engine.dispose()
    
    print("\n" + "=" * 50)
    print("✅ All data loaded successfully!")
    print(f"Database: PostgreSQL - {DB_CONFIG['database']}")
    print("=" * 50)

if __name__ == "__main__":
    main()