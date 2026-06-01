"""
Coverage Quality Score
======================
For each pass play, how difficult was the coverage to complete against?

Method
------
1. Bucket plays: short (<10 yds), medium (10-20 yds), deep (>20 yds)
2. Train one XGBoost model per bucket via 5-fold CV; collect out-of-fold
   P(incompletion) predictions so every play gets an unbiased score
3. Raw coverage score = P(incompletion) from its bucket's model
4. Normalize across the full dataset: piecewise-linear so
     min  -> 0 | league mean -> 50 | max -> 100
5. Write coverage_quality_score back to data/features/feature_table.csv
6. Report score distribution + top/bottom 10 defenders (>= 30 plays)
"""

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score
from xgboost import XGBClassifier

# ─────────────────────────────────────────────────────────────────────────────
# 1.  Load + preprocess  (identical to train_completion_model.py)
# ─────────────────────────────────────────────────────────────────────────────
df_orig = pd.read_csv("data/features/feature_table.csv")
print(f"Loaded: {df_orig.shape[0]:,} rows x {df_orig.shape[1]} columns")

df = df_orig.copy()

# -- reaction time imputation + flag
p95 = df["nearest_reaction_time"].quantile(0.95)
df["reaction_detected"]            = df["nearest_reaction_time"].notna().astype(int)
df["nearest_reaction_time"]        = df["nearest_reaction_time"].fillna(p95)
df["nearest_baseline_speed"]       = df["nearest_baseline_speed"].fillna(df["nearest_baseline_speed"].median())
df["nearest_reaction_frame"]       = df["nearest_reaction_frame"].fillna(df["nearest_reaction_frame"].median())
df["nearest_avg_dist_to_receiver"] = df["nearest_avg_dist_to_receiver"].fillna(
    df["nearest_avg_dist_to_receiver"].median()
)

# -- columns to drop  (preserve nearest_defender_name for ranking — drop it only from X)
user_drops = ["pass_result", "penalty_yards", "yardline_side", "receiver",
              "game_id", "play_id"]
leakage    = ["yards_gained", "pre_penalty_yards_gained", "expected_points_added",
              "home_team_win_probability_added", "visitor_team_win_probility_added"]
junk       = ["play_description", "game_date", "game_time_eastern", "game_clock",
              "season", "play_nullified_by_penalty",
              "nearest_defender_id",               # numeric ID, not a feature
              "possession_team", "defensive_team",
              "home_team_abbr", "visitor_team_abbr"]

# keep nearest_defender_name in df for reporting but exclude from X below
df = df.drop(columns=user_drops + leakage + junk)

# -- fill minor categorical nulls
for col in ["route_of_targeted_receiver", "team_coverage_man_zone",
            "team_coverage_type", "pass_location_type"]:
    df[col] = df[col].fillna(df[col].mode()[0])

df["play_action"] = df["play_action"].astype(int)

# -- one-hot encode
ohe_cols = ["route_of_targeted_receiver", "team_coverage_type",
            "team_coverage_man_zone",      "offense_formation",
            "receiver_alignment",          "dropback_type",
            "pass_location_type"]
df = pd.get_dummies(df, columns=ohe_cols, drop_first=False)

TARGET    = "is_complete"
DROP_FROM_X = [TARGET, "nearest_defender_name", "pass_length"]   # kept in df but not fed to model
FEAT_COLS = [c for c in df.columns if c not in DROP_FROM_X]

print(f"Model features: {len(FEAT_COLS)}")

# ─────────────────────────────────────────────────────────────────────────────
# 2.  Depth buckets
# ─────────────────────────────────────────────────────────────────────────────
def depth_bucket(x):
    if x < 10:   return "short"
    elif x <= 20: return "medium"
    else:         return "deep"

df["depth_bucket"]      = df["pass_length"].apply(depth_bucket)
df_orig["depth_bucket"] = df["depth_bucket"].values

bucket_order = ["short", "medium", "deep"]
bucket_labels = {"short": "Short (<10 yds)", "medium": "Medium (10-20 yds)", "deep": "Deep (>20 yds)"}

# ─────────────────────────────────────────────────────────────────────────────
# 3.  Per-bucket 5-fold OOF predictions
# ─────────────────────────────────────────────────────────────────────────────
raw_scores = pd.Series(np.nan, index=df.index)

print("\n" + "=" * 60)
print("5-Fold OOF XGBoost per depth bucket")
print("=" * 60)

skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

for bkt in bucket_order:
    mask   = df["depth_bucket"] == bkt
    idx    = df.index[mask]
    X_bkt  = df.loc[mask, FEAT_COLS]
    y_bkt  = df.loc[mask, TARGET]

    oof_proba = np.zeros(len(idx))
    fold_aucs = []

    for fold, (tr_idx, va_idx) in enumerate(skf.split(X_bkt, y_bkt)):
        X_tr, X_va = X_bkt.iloc[tr_idx], X_bkt.iloc[va_idx]
        y_tr, y_va = y_bkt.iloc[tr_idx], y_bkt.iloc[va_idx]

        spw = (y_tr == 0).sum() / (y_tr == 1).sum()
        mdl = XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8,
            scale_pos_weight=spw, eval_metric="logloss",
            random_state=42 + fold, n_jobs=-1, verbosity=0,
        )
        mdl.fit(X_tr, y_tr, verbose=False)

        va_proba = mdl.predict_proba(X_va)[:, 1]   # P(complete)
        oof_proba[va_idx] = 1 - va_proba            # P(incomplete) = raw coverage score
        fold_aucs.append(roc_auc_score(y_va, va_proba))

    raw_scores.loc[idx] = oof_proba
    mean_auc = np.mean(fold_aucs)
    comp_rate = y_bkt.mean()
    print(f"\n[{bucket_labels[bkt]}]  N={mask.sum():,}  "
          f"comp_rate={comp_rate*100:.1f}%  mean_OOF_AUC={mean_auc:.4f}")
    print(f"  Raw score range: {oof_proba.min():.4f} – {oof_proba.max():.4f}  "
          f"mean={oof_proba.mean():.4f}")

print(f"\nPlays with raw scores: {raw_scores.notna().sum():,}")

# ─────────────────────────────────────────────────────────────────────────────
# 4.  Normalize to 0-100, league mean = 50
#     Piecewise-linear: [min, mean] -> [0, 50] and [mean, max] -> [50, 100]
# ─────────────────────────────────────────────────────────────────────────────
r       = raw_scores.dropna()
r_min   = r.min()
r_mean  = r.mean()
r_max   = r.max()

print(f"\nRaw score stats — min={r_min:.4f}  mean={r_mean:.4f}  max={r_max:.4f}")

def normalize(s):
    below = s < r_mean
    result = pd.Series(np.nan, index=s.index)
    result[below]  = (s[below]  - r_min)  / (r_mean - r_min)  * 50
    result[~below] = (s[~below] - r_mean) / (r_max  - r_mean) * 50 + 50
    return result

coverage_score = normalize(raw_scores)
df_orig["coverage_quality_score"] = coverage_score.round(2)

# ─────────────────────────────────────────────────────────────────────────────
# 5.  Save back to feature_table.csv
# ─────────────────────────────────────────────────────────────────────────────
# Drop the temporary depth_bucket column before saving
df_orig = df_orig.drop(columns=["depth_bucket"])
df_orig.to_csv("data/features/feature_table.csv", index=False)
print("\nSaved coverage_quality_score to data/features/feature_table.csv")

# ─────────────────────────────────────────────────────────────────────────────
# 6.  Score distribution
# ─────────────────────────────────────────────────────────────────────────────
cs = df_orig["coverage_quality_score"].dropna()

print("\n" + "=" * 60)
print("COVERAGE QUALITY SCORE — DISTRIBUTION")
print("=" * 60)
dist_stats = {
    "Mean":   cs.mean(),
    "Std":    cs.std(),
    "Min":    cs.min(),
    "p5":     cs.quantile(0.05),
    "p25":    cs.quantile(0.25),
    "Median": cs.median(),
    "p75":    cs.quantile(0.75),
    "p95":    cs.quantile(0.95),
    "Max":    cs.max(),
}
for k, v in dist_stats.items():
    print(f"  {k:<8}: {v:.2f}")

print()
print("By depth bucket:")
for bkt in bucket_order:
    sub = df_orig[df_orig["pass_length"].apply(depth_bucket) == bkt]["coverage_quality_score"].dropna()
    print(f"  {bucket_labels[bkt]:<22}  N={len(sub):>5,}  "
          f"mean={sub.mean():.1f}  std={sub.std():.1f}  "
          f"p25={sub.quantile(.25):.1f}  p75={sub.quantile(.75):.1f}")

# ─────────────────────────────────────────────────────────────────────────────
# 7.  Top / bottom 10 defenders  (>= 30 plays)
# ─────────────────────────────────────────────────────────────────────────────
defender_stats = (
    df_orig
    .dropna(subset=["nearest_defender_name", "coverage_quality_score"])
    .groupby("nearest_defender_name")["coverage_quality_score"]
    .agg(plays="count", avg_score="mean", std_score="std", median_score="median")
    .query("plays >= 30")
    .sort_values("avg_score", ascending=False)
    .round(2)
)

print("\n" + "=" * 60)
print("TOP 10 DEFENDERS — Highest Coverage Quality Score")
print("(harder to complete against = higher score)")
print("=" * 60)
print(f"{'Defender':<28} {'Plays':>6}  {'Avg':>6}  {'Std':>6}  {'Median':>7}")
print("-" * 60)
for name, row in defender_stats.head(10).iterrows():
    print(f"{name:<28} {int(row.plays):>6}  {row.avg_score:>6.1f}  "
          f"{row.std_score:>6.1f}  {row.median_score:>7.1f}")

print("\n" + "=" * 60)
print("BOTTOM 10 DEFENDERS — Lowest Coverage Quality Score")
print("(easier to complete against = lower score)")
print("=" * 60)
print(f"{'Defender':<28} {'Plays':>6}  {'Avg':>6}  {'Std':>6}  {'Median':>7}")
print("-" * 60)
for name, row in defender_stats.tail(10).iterrows():
    print(f"{name:<28} {int(row.plays):>6}  {row.avg_score:>6.1f}  "
          f"{row.std_score:>6.1f}  {row.median_score:>7.1f}")

print(f"\nTotal qualified defenders (>=30 plays): {len(defender_stats)}")
