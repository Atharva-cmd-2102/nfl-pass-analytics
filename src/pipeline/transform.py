"""
Feature Engineering Module
Calculates metrics from tracking data
"""

import pandas as pd
import numpy as np


def calculate_separation(tracking_df):
    """
    Calculate receiver separation from nearest defender for each frame
    
    Returns: DataFrame with separation metrics per frame
    """
    results = []
    
    # Group by game, play, and frame
    for (game_id, play_id, frame_id), frame_data in tracking_df.groupby(['game_id', 'play_id', 'frame_id']):
        
        # Get target receiver
        target = frame_data[frame_data['player_role'] == 'Targeted Receiver']
        if len(target) == 0:
            continue
        target = target.iloc[0]
        
        # Get defenders
        defenders = frame_data[frame_data['player_role'] == 'Defensive Coverage']
        if len(defenders) == 0:
            continue
        
        # Calculate distances
        distances = np.sqrt((defenders['x'] - target['x'])**2 + 
                           (defenders['y'] - target['y'])**2)
        
        results.append({
            'game_id': game_id,
            'play_id': play_id,
            'frame_id': frame_id,
            'target_receiver_name': target['player_name'],
            'separation_min': distances.min(),
            'separation_2nd': distances.nsmallest(2).iloc[-1] if len(distances) >= 2 else None
        })
    
    return pd.DataFrame(results)


def calculate_reaction_time(tracking_df, release_frame=15, min_speed_threshold=1.5):
    """
    Calculate defender reaction time after ball release.

    Improvements over naive approach:
    - Minimum absolute speed threshold prevents near-stationary defenders
      from false-triggering on noise
    - Requires 2 consecutive frames above threshold to filter spikes
    - Linear interpolation between frames for sub-frame precision
    - Tracks avg distance to targeted receiver per defender

    release_frame: estimated frame when ball is released (default: 15)
    min_speed_threshold: minimum speed (yds/s) to count as a reaction (default: 1.5)
    """
    results = []
    print(f"Processing {len(tracking_df)} frames...")
    for (game_id, play_id), play_data in tracking_df.groupby(['game_id', 'play_id']):

        # Get targeted receiver positions for distance calculation
        receiver_data = play_data[play_data['player_role'] == 'Targeted Receiver']
        defenders = play_data[play_data['player_role'] == 'Defensive Coverage']

        for defender_id in defenders['nfl_id'].unique():
            defender_frames = play_data[play_data['nfl_id'] == defender_id].sort_values('frame_id')

            if len(defender_frames) < release_frame:
                continue

            # Baseline speed (frames 10-15, before release)
            baseline_frames = defender_frames[(defender_frames['frame_id'] >= 10) &
                                             (defender_frames['frame_id'] <= release_frame)]

            if len(baseline_frames) == 0:
                continue

            baseline_speed = baseline_frames['s'].mean()

            # Find reaction after release
            after_release = defender_frames[defender_frames['frame_id'] > release_frame]

            if len(after_release) == 0:
                continue

            # Minimum absolute threshold prevents false triggers from low baselines
            threshold = max(baseline_speed * 1.3, min_speed_threshold)

            # Find 2 consecutive frames above threshold
            speeds = after_release[['frame_id', 's']].reset_index(drop=True)
            above = speeds['s'] > threshold
            # Two consecutive: current AND next frame both above
            consecutive = above & above.shift(-1, fill_value=False)

            if not consecutive.any():
                continue

            first_idx = consecutive.idxmax()
            reaction_frame = int(speeds.loc[first_idx, 'frame_id'])
            speed_at_reaction = speeds.loc[first_idx, 's']

            # Linear interpolation for sub-frame precision
            prev_frame_data = defender_frames[defender_frames['frame_id'] == reaction_frame - 1]
            if len(prev_frame_data) > 0 and speed_at_reaction > threshold:
                speed_prev = prev_frame_data.iloc[0]['s']
                if speed_at_reaction != speed_prev:
                    fraction = (threshold - speed_prev) / (speed_at_reaction - speed_prev)
                    fraction = max(0.0, min(1.0, fraction))  # clamp to [0, 1]
                    reaction_time = ((reaction_frame - 1 + fraction) - release_frame) * 0.1
                else:
                    reaction_time = (reaction_frame - release_frame) * 0.1
            else:
                reaction_time = (reaction_frame - release_frame) * 0.1

            reaction_time = round(reaction_time, 4)

            # Average distance from this defender to the targeted receiver
            avg_dist = np.nan
            if len(receiver_data) > 0:
                merged = defender_frames.merge(
                    receiver_data[['frame_id', 'x', 'y']],
                    on='frame_id', suffixes=('_def', '_rec')
                )
                if len(merged) > 0:
                    dists = np.sqrt((merged['x_def'] - merged['x_rec'])**2 +
                                   (merged['y_def'] - merged['y_rec'])**2)
                    avg_dist = round(dists.mean(), 2)

            results.append({
                'game_id': game_id,
                'play_id': play_id,
                'defender_id': defender_id,
                'defender_name': defender_frames.iloc[0]['player_name'],
                'baseline_speed': baseline_speed,
                'reaction_frame': reaction_frame,
                'reaction_time': reaction_time,
                'avg_distance_to_receiver': avg_dist
            })
    print(f"Found {len(results)} reactions")
    return pd.DataFrame(results)


if __name__ == "__main__":
    # Test the function
    print("Feature engineering module loaded")