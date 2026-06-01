import pandas as pd
import os

# Define paths
DATA_DIR = "../../data/raw"
SUPP_FILE = os.path.join(DATA_DIR, "supplementary_data.csv")
INPUT_FILE = os.path.join(DATA_DIR, "train", "input_2023_w01.csv")
OUTPUT_FILE = os.path.join(DATA_DIR, "train", "output_2023_w01.csv")

def load_supplementary():
    """Load supplementary data"""
    print("Loading supplementary data...")
    df = pd.read_csv(SUPP_FILE)
    print(f"Loaded {len(df)} plays")
    return df

def load_tracking_all_weeks():
    """Load tracking data for all weeks"""
    all_input = []
    all_output = []
    
    for week in range(1, 19):  # Weeks 1-18
        week_str = f"{week:02d}"  # Format as 01, 02, etc.
        input_file = os.path.join(DATA_DIR, "train", f"input_2023_w{week_str}.csv")
        output_file = os.path.join(DATA_DIR, "train", f"output_2023_w{week_str}.csv")
        
        print(f"Loading week {week}...")
        input_df = pd.read_csv(input_file, low_memory=False)
        output_df = pd.read_csv(output_file, low_memory=False)
        
        all_input.append(input_df)
        all_output.append(output_df)
    
    # Combine all weeks
    combined_input = pd.concat(all_input, ignore_index=True)
    combined_output = pd.concat(all_output, ignore_index=True)
    
    print(f"Total input frames: {len(combined_input)}")
    print(f"Total output frames: {len(combined_output)}")
    
    return combined_input, combined_output

if __name__ == "__main__":
    # Test the functions
    supp = load_supplementary()
    input_data, output_data = load_tracking_all_weeks()
    
    print("\nSupplementary columns:", supp.columns.tolist()[:5], "...")
    print("Tracking columns:", input_data.columns.tolist()[:5], "...")