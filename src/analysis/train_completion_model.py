"""
XGBoost binary classifier — predict pass completion (is_complete).

Input : data/features/feature_table.csv
Output: data/features/feature_importances.png
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
from xgboost import XGBClassifier

# ── 1. Load ───────────────────────────────────────────────────────────────────
df = pd.read_csv("data/features/feature_table.csv")
print(f"Loaded: {df.shape[0]:,} rows × {df.shape[1]} columns")

# ── 2. Impute nearest_reaction_time + reaction_detected flag ──────────────────
p95 = df["nearest_reaction_time"].quantile(0.95)
print(f"\n95th-percentile reaction time (imputation value): {p95:.4f}s")

df["reaction_detected"] = df["nearest_reaction_time"].notna().astype(int)
df["nearest_reaction_time"]      = df["nearest_reaction_time"].fillna(p95)
df["nearest_baseline_speed"]     = df["nearest_baseline_speed"].fillna(
    df["nearest_baseline_speed"].median()
)
df["nearest_reaction_frame"]     = df["nearest_reaction_frame"].fillna(
    df["nearest_reaction_frame"].median()
)
df["nearest_avg_dist_to_receiver"] = df["nearest_avg_dist_to_receiver"].fillna(
    df["nearest_avg_dist_to_receiver"].median()
)

# ── 3. Drop columns ───────────────────────────────────────────────────────────
# Explicitly requested drops
user_drops = ["pass_result", "penalty_yards", "yardline_side", "receiver",
              "game_id", "play_id"]

# Post-play leakage (outcome values only known after the play)
leakage = ["yards_gained", "pre_penalty_yards_gained",
           "expected_points_added",
           "home_team_win_probability_added",
           "visitor_team_win_probility_added"]

# Non-informative / identifier / free-text columns
junk = ["play_description", "game_date", "game_time_eastern", "game_clock",
        "season",                     # single value (2023)
        "play_nullified_by_penalty",  # single value (N)
        "nearest_defender_id",        # numeric ID, not a feature
        "nearest_defender_name",      # high-cardinality name
        "possession_team", "defensive_team",
        "home_team_abbr", "visitor_team_abbr"]

df = df.drop(columns=user_drops + leakage + junk)
print(f"After drops: {df.shape[1]} columns remaining")

# ── 4. Fill remaining minor nulls before encoding ────────────────────────────
for col in ["route_of_targeted_receiver", "team_coverage_man_zone",
            "team_coverage_type", "pass_location_type"]:
    df[col] = df[col].fillna(df[col].mode()[0])

# ── 5. Encode categoricals ────────────────────────────────────────────────────
# play_action bool → int
df["play_action"] = df["play_action"].astype(int)

# User-specified OHE columns
ohe_user = ["route_of_targeted_receiver", "team_coverage_type",
            "team_coverage_man_zone", "offense_formation"]

# Additional low-cardinality categoricals
ohe_extra = ["receiver_alignment", "dropback_type", "pass_location_type"]

df = pd.get_dummies(df, columns=ohe_user + ohe_extra, drop_first=False)
print(f"After one-hot encoding: {df.shape[1]} columns")

# ── 6. Final null check ───────────────────────────────────────────────────────
remaining_nulls = df.isnull().sum()
if remaining_nulls.any():
    print("\nRemaining nulls after prep:")
    print(remaining_nulls[remaining_nulls > 0].to_string())
else:
    print("\nNo remaining nulls — ready to model.")

# ── 7. Train / test split ─────────────────────────────────────────────────────
TARGET = "is_complete"
X = df.drop(columns=[TARGET])
y = df[TARGET]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)
print(f"\nTrain: {X_train.shape[0]:,} rows | Test: {X_test.shape[0]:,} rows")
print(f"Class balance (train) — complete: {y_train.mean()*100:.1f}%  "
      f"incomplete: {(1-y_train.mean())*100:.1f}%")

# ── 8. Train XGBoost ──────────────────────────────────────────────────────────
scale_pos_weight = (y_train == 0).sum() / (y_train == 1).sum()

model = XGBClassifier(
    n_estimators=400,
    max_depth=5,
    learning_rate=0.05,
    subsample=0.8,
    colsample_bytree=0.8,
    scale_pos_weight=scale_pos_weight,
    eval_metric="logloss",
    random_state=42,
    n_jobs=-1,
)

model.fit(
    X_train, y_train,
    eval_set=[(X_test, y_test)],
    verbose=50,
)

# ── 9. Evaluate ───────────────────────────────────────────────────────────────
y_pred  = model.predict(X_test)
y_proba = model.predict_proba(X_test)[:, 1]
auc     = roc_auc_score(y_test, y_proba)

print("\n" + "=" * 60)
print("CLASSIFICATION REPORT")
print("=" * 60)
print(classification_report(y_test, y_pred, target_names=["Incomplete", "Complete"]))
print(f"ROC-AUC: {auc:.4f}")

# ── 10. Feature importance plot (top 20) ──────────────────────────────────────
importance = (
    pd.Series(model.feature_importances_, index=X.columns)
    .sort_values(ascending=False)
    .head(20)
)

fig, ax = plt.subplots(figsize=(10, 7))
importance[::-1].plot(kind="barh", ax=ax, color="steelblue", edgecolor="white")
ax.set_title("XGBoost Feature Importances — Top 20\n(Pass Completion Prediction)", fontsize=13)
ax.set_xlabel("Importance Score (gain)", fontsize=11)
ax.tick_params(axis="y", labelsize=9)
plt.tight_layout()

out_path = "data/features/feature_importances.png"
fig.savefig(out_path, dpi=150)
print(f"\nFeature importance plot saved to {out_path}")

print("\nTop 20 features:")
print(importance.to_string())
