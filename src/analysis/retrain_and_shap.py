"""
Retrain XGBoost with tighter regularization, check overfitting improvement,
and regenerate all SHAP plots if the train-test AUC gap improves vs 0.155.

Saves model to data/features/xgb_completion_model.json if gap improved.
"""

import os
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import shap
import joblib

from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, classification_report
from xgboost import XGBClassifier

PREVIOUS_GAP  = 0.155
OUT_DIR       = "data/outputs/shap"
MODEL_PATH    = "data/features/xgb_completion_model.json"
os.makedirs(OUT_DIR, exist_ok=True)

# ─────────────────────────────────────────────────────────────────────────────
# 1.  Preprocessing  (identical to train_completion_model.py)
# ─────────────────────────────────────────────────────────────────────────────
df_orig = pd.read_csv("data/features/feature_table.csv")
df = df_orig.copy()

p95 = df["nearest_reaction_time"].quantile(0.95)
df["reaction_detected"]            = df["nearest_reaction_time"].notna().astype(int)
df["nearest_reaction_time"]        = df["nearest_reaction_time"].fillna(p95)
df["nearest_baseline_speed"]       = df["nearest_baseline_speed"].fillna(df["nearest_baseline_speed"].median())
df["nearest_reaction_frame"]       = df["nearest_reaction_frame"].fillna(df["nearest_reaction_frame"].median())
df["nearest_avg_dist_to_receiver"] = df["nearest_avg_dist_to_receiver"].fillna(
    df["nearest_avg_dist_to_receiver"].median()
)

user_drops = ["pass_result", "penalty_yards", "yardline_side", "receiver",
              "game_id", "play_id"]
leakage    = ["yards_gained", "pre_penalty_yards_gained", "expected_points_added",
              "home_team_win_probability_added", "visitor_team_win_probility_added"]
junk       = ["play_description", "game_date", "game_time_eastern", "game_clock",
              "season", "play_nullified_by_penalty",
              "nearest_defender_id", "nearest_defender_name",
              "possession_team", "defensive_team", "home_team_abbr", "visitor_team_abbr"]

df = df.drop(columns=user_drops + leakage + junk)

for col in ["route_of_targeted_receiver", "team_coverage_man_zone",
            "team_coverage_type", "pass_location_type"]:
    df[col] = df[col].fillna(df[col].mode()[0])

df["play_action"] = df["play_action"].astype(int)

ohe_cols = ["route_of_targeted_receiver", "team_coverage_type",
            "team_coverage_man_zone",      "offense_formation",
            "receiver_alignment",          "dropback_type",
            "pass_location_type"]
df = pd.get_dummies(df, columns=ohe_cols, drop_first=False)

TARGET    = "is_complete"
FEAT_COLS = [c for c in df.columns if c != TARGET]
X = df[FEAT_COLS]
y = df[TARGET]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)
test_orig_idx = X_test.index

print(f"Train: {len(X_train):,}  Test: {len(X_test):,}  Features: {len(FEAT_COLS)}")
print(f"Class balance (train) — complete: {y_train.mean()*100:.1f}%")

# ─────────────────────────────────────────────────────────────────────────────
# 2.  Train with tighter regularization
# ─────────────────────────────────────────────────────────────────────────────
params = {
    "max_depth":           4,
    "min_child_weight":    10,
    "subsample":           0.8,
    "colsample_bytree":    0.8,
    "reg_alpha":           0.1,
    "reg_lambda":          2.0,
    "learning_rate":       0.05,
    "n_estimators":        500,
    "early_stopping_rounds": 30,
    "scale_pos_weight":    2.2,
    "eval_metric":         "logloss",
    "random_state":        42,
    "n_jobs":              -1,
}

model = XGBClassifier(**params)
model.fit(X_train, y_train, eval_set=[(X_test, y_test)], verbose=False)

best_iter   = model.best_iteration
train_auc   = roc_auc_score(y_train, model.predict_proba(X_train)[:, 1])
test_auc    = roc_auc_score(y_test,  model.predict_proba(X_test)[:, 1])
gap         = train_auc - test_auc
gap_delta   = gap - PREVIOUS_GAP
improved    = gap < PREVIOUS_GAP

# ─────────────────────────────────────────────────────────────────────────────
# 3.  Report
# ─────────────────────────────────────────────────────────────────────────────
print()
print("=" * 58)
print("OVERFITTING CHECK")
print("=" * 58)
print(f"  Best iteration     : {best_iter}  (of {params['n_estimators']} max)")
print(f"  Train AUC          : {train_auc:.4f}")
print(f"  Test  AUC          : {test_auc:.4f}")
print(f"  Gap                : {gap:.4f}")
print(f"  Previous gap       : {PREVIOUS_GAP:.4f}")
print(f"  Change             : {gap_delta:+.4f}  "
      f"({'IMPROVED' if improved else 'NO IMPROVEMENT'})")
print()

y_pred = model.predict(X_test)
print("Classification report (test set):")
print(classification_report(y_test, y_pred, target_names=["Incomplete", "Complete"]))

if not improved:
    print("Gap did NOT improve vs previous model (0.155).")
    print("SHAP plots not regenerated. No model saved.")
    sys.exit(0)

# ─────────────────────────────────────────────────────────────────────────────
# 4.  Gap improved — save model
# ─────────────────────────────────────────────────────────────────────────────
model.save_model(MODEL_PATH)
# Also save feature column list alongside the model
pd.Series(FEAT_COLS).to_csv("data/features/xgb_feature_cols.csv", index=False, header=False)
print(f"Model saved  -> {MODEL_PATH}")
print(f"Feature list -> data/features/xgb_feature_cols.csv  ({len(FEAT_COLS)} features)")

# ─────────────────────────────────────────────────────────────────────────────
# 5.  Regenerate all SHAP plots
# ─────────────────────────────────────────────────────────────────────────────
print()
print("=" * 58)
print("REGENERATING SHAP PLOTS")
print("=" * 58)

explainer   = shap.TreeExplainer(model)
shap_values = explainer(X_test)
print(f"  SHAP values shape: {shap_values.values.shape}")

# ── A: Bar (mean |SHAP|, top 15) ─────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 7))
shap.plots.bar(shap_values, max_display=15, ax=ax, show=False)
ax.set_title("Mean |SHAP Value| — Top 15 Features\n(Pass Completion Model, regularized)", fontsize=12)
plt.tight_layout()
fig.savefig(f"{OUT_DIR}/shap_summary_bar.png", dpi=150, bbox_inches="tight")
plt.close(fig)
print("  Saved shap_summary_bar.png")

# ── B: Beeswarm (top 15) ─────────────────────────────────────────────────────
plt.figure(figsize=(11, 8))
shap.plots.beeswarm(shap_values, max_display=15, plot_size=None, show=False)
plt.title("SHAP Beeswarm — Direction & Magnitude per Play\n(top 15 features, positive = toward completion)",
          fontsize=11)
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/shap_summary_beeswarm.png", dpi=150, bbox_inches="tight")
plt.close()
print("  Saved shap_summary_beeswarm.png")

# ── C: Dependence — min_separation coloured by avg_separation ────────────────
fig, ax = plt.subplots(figsize=(9, 6))
shap.plots.scatter(
    shap_values[:, "min_separation"],
    color=shap_values[:, "avg_separation"],
    ax=ax, show=False,
)
ax.set_xlabel("min_separation (yards)", fontsize=11)
ax.set_ylabel("SHAP value for min_separation\n(positive = toward completion)", fontsize=11)
ax.set_title("SHAP Dependence Plot — min_separation\n(coloured by avg_separation)", fontsize=12)
ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
plt.tight_layout()
fig.savefig(f"{OUT_DIR}/shap_dependence_separation.png", dpi=150, bbox_inches="tight")
plt.close(fig)
print("  Saved shap_dependence_separation.png")

# ── D–F: Waterfall plots — best / worst / average coverage play ───────────────
cqs_test = df_orig.loc[test_orig_idx, "coverage_quality_score"].reset_index(drop=True)
best_pos  = int(cqs_test.idxmax())
worst_pos = int(cqs_test.idxmin())
avg_pos   = int((cqs_test - 50).abs().idxmin())

def save_waterfall(pos, label, filename):
    sv   = shap_values[pos]
    cqs  = cqs_test.iloc[pos]
    prob = float(model.predict_proba(X_test.iloc[[pos]])[0, 1])
    actual = "Complete" if y_test.iloc[pos] == 1 else "Incomplete"
    plt.figure(figsize=(11, 7))
    shap.plots.waterfall(sv, max_display=12, show=False)
    plt.title(
        f"SHAP Waterfall — {label}\n"
        f"Coverage Quality Score: {cqs:.1f}  |  P(complete): {prob:.3f}  |  Actual: {actual}",
        fontsize=11, pad=10,
    )
    plt.tight_layout()
    plt.savefig(f"{OUT_DIR}/{filename}", dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  {label:<30}  CQS={cqs:.1f}  P(complete)={prob:.3f}  Actual={actual[0]}"
          f"  -> {filename}")

save_waterfall(best_pos,  "Best Defensive Play (CQS max)",  "shap_waterfall_best.png")
save_waterfall(worst_pos, "Worst Defensive Play (CQS min)", "shap_waterfall_worst.png")
save_waterfall(avg_pos,   "Most Average Play (CQS ~50)",    "shap_waterfall_average.png")

# ─────────────────────────────────────────────────────────────────────────────
# 6.  Top-10 summary table
# ─────────────────────────────────────────────────────────────────────────────
sv_array = shap_values.values
mean_abs = np.abs(sv_array).mean(axis=0)
mean_dir_flipped = -sv_array.mean(axis=0)   # flipped: + = toward incomplete
top10_idx = np.argsort(mean_abs)[::-1][:10]
feat_names = list(X_test.columns)

print()
print("=" * 72)
print("TOP 10 FEATURES BY MEAN |SHAP VALUE|")
print("Direction: positive = toward incompletion | negative = toward completion")
print("=" * 72)
print(f"  {'#':<3} {'Feature':<42} {'Mean |SHAP|':>12}  {'Avg Dir':>8}  Interpretation")
print(f"  {'-'*3} {'-'*42} {'-'*12}  {'-'*8}  {'-'*28}")
for rank, i in enumerate(top10_idx, 1):
    m_abs = mean_abs[i]
    m_dir = mean_dir_flipped[i]
    interp = "favors defense" if m_dir > 0 else "favors offense"
    print(f"  {rank:<3} {feat_names[i]:<42} {m_abs:>12.4f}  {m_dir:>+8.4f}  {interp}")
