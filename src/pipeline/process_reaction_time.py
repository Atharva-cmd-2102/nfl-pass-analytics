"""
Process all weeks and calculate reaction time
"""

import pandas as pd
from load_data import load_tracking_all_weeks
from transform import calculate_reaction_time

def main():
    print("=" * 50)
    print("Processing All Weeks - Reaction Time Calculation")
    print("=" * 50)
    
    # Load data
    print("\n1. Loading data...")
    input_df, output_df = load_tracking_all_weeks()
    
    # Calculate reaction times
    print("\n2. Calculating reaction times...")
    print("This may take 10-15 minutes...")
    reactions = calculate_reaction_time(input_df)
    
    # Save results
    print("\n3. Saving results...")
    output_path = "../../data/processed/all_weeks_reaction_time.csv"
    reactions.to_csv(output_path, index=False)
    
    print(f"\n✅ Complete!")
    print(f"Processed {len(reactions)} defender reactions")
    print(f"Saved to: {output_path}")
    
    # Show summary stats
    print("\nReaction time summary:")
    print(reactions['reaction_time'].describe())

if __name__ == "__main__":
    main()