"""
Process all weeks and calculate separation
"""

import pandas as pd
from load_data import load_supplementary, load_tracking_all_weeks
from transform import calculate_separation

def main():
    print("=" * 50)
    print("Processing All Weeks - Separation Calculation")
    print("=" * 50)
    
    # Load data
    print("\n1. Loading data...")
    supp = load_supplementary()
    input_df, output_df = load_tracking_all_weeks()
    
    # Calculate separation
    print("\n2. Calculating separation...")
    print("This may take 5-10 minutes...")
    sep_results = calculate_separation(input_df)
    
    # Aggregate to play level
    print("\n3. Aggregating to play level...")
    play_summary = sep_results.groupby(['game_id', 'play_id']).agg({
        'separation_min': ['mean', 'min', 'max'],
        'separation_2nd': 'mean',
        'target_receiver_name': 'first'
    }).reset_index()
    
    play_summary.columns = ['game_id', 'play_id', 'avg_separation', 'min_separation', 
                            'max_separation', 'avg_2nd_defender', 'receiver']
    
    # Save results
    print("\n4. Saving results...")
    output_path = "../../data/processed/all_weeks_separation.csv"
    play_summary.to_csv(output_path, index=False)
    
    print(f"\n✅ Complete!")
    print(f"Processed {len(play_summary)} plays")
    print(f"Saved to: {output_path}")

if __name__ == "__main__":
    main()