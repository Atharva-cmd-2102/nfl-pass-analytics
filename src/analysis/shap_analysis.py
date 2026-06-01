"""
SHAP Analysis — Pass Completion XGBoost Model
==============================================
Step 1: Overfit check (train AUC vs test AUC)
Step 2: Global SHAP — bar, beeswarm, dependence plot for min_separation
Step 3: Local SHAP — waterfall plots for best / worst / average coverage play
Step 4: Summary table of top 10 features by mean |SHAP|

Note on sign convention: SHAP values here use the model's target direction —
  positive SHAP = pushes toward is_complete=1 (completion)
  negative SHAP = pushes toward is_complete=0 (incompletion / good defense)
The summary table flips this so positive = toward incompletion, per the request.

Outputs: data/outputs/shap/shap_summary_bar.png
         data/outputs/shap/shap_summary_beeswarm.png
         data/outputs/shap/shap_dependence_separation.png
         data/outputs/shap/shap_waterfall_best.png
         data/outputs/shap/shap_waterfall_worst.png
         data/outputs/shap/shap_waterfall_average.png
"""

import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import shap

from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score
from xgboost import XGBClassifier

OUT_DIR = "data/outputs/shap"
os.makedirs(OUT_DIR, exist_ok=True)

# ─────────────────────────────────────────────────────────────────────────────
# 1.  Reproduce preprocessing from train_completion_model.py exactly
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

# Also track original-row indices for local SHAP plays
test_orig_idx = X_test.index   # maps back into df_orig

# ─────────────────────────────────────────────────────────────────────────────
# 2.  Train model (identical hyperparameters)
# ─────────────────────────────────────────────────────────────────────────────
scale_pos_weight = (y_train == 0).sum() / (y_train == 1).sum()

model = XGBClassifier(
    n_estimators=400, max_depth=5, learning_rate=0.05,
    subsample=0.8, colsample_bytree=0.8,
    scale_pos_weight=scale_pos_weight,
    eval_metric="logloss", random_state=42, n_jobs=-1,
    early_stopping_rounds=20,
)
model.fit(X_train, y_train, eval_set=[(X_test, y_test)], verbose=False)
print(f"  Best iteration: {model.best_iteration}  (of 400 max)")

# ─────────────────────────────────────────────────────────────────────────────
# STEP 1 — Overfitting check
# ─────────────────────────────────────────────────────────────────────────────
train_auc = roc_auc_score(y_train, model.predict_proba(X_train)[:, 1])
test_auc  = roc_auc_score(y_test,  model.predict_proba(X_test)[:, 1])

print("=" * 55)
print("STEP 1 — OVERFITTING CHECK")
print("=" * 55)
print(f"  Train AUC : {train_auc:.4f}")
print(f"  Test AUC  : {test_auc:.4f}")
print(f"  Gap       : {train_auc - test_auc:.4f}  ", end="")
gap = train_auc - test_auc
if gap < 0.02:
    print("(healthy — minimal overfitting)")
elif gap < 0.05:
    print("(acceptable — slight overfitting)")
else:
    print("(WARNING — notable overfitting)")

# ─────────────────────────────────────────────────────────────────────────────
# STEP 2 — Global SHAP analysis
# ─────────────────────────────────────────────────────────────────────────────
print("\n" + "=" * 55)
print("STEP 2 — COMPUTING SHAP VALUES (test set)")
print("=" * 55)

explainer   = shap.TreeExplainer(model)
shap_values = explainer(X_test)   # returns shap.Explanation object
print(f"  SHAP values shape: {shap_values.values.shape}")

# ── Plot A: Bar chart (mean |SHAP|, top 15) ───────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 7))
shap.plots.bar(shap_values, max_display=15, ax=ax, show=False)
ax.set_title("Mean |SHAP Value| — Top 15 Features\n(Pass Completion Model)", fontsize=12)
plt.tight_layout()
fig.savefig(f"{OUT_DIR}/shap_summary_bar.png", dpi=150, bbox_inches="tight")
plt.close(fig)
print(f"  Saved shap_summary_bar.png")

# ── Plot B: Beeswarm (direction + magnitude, top 15) ─────────────────────────
# beeswarm manages its own figure sizing — don't pass an ax
plt.figure(figsize=(11, 8))
shap.plots.beeswarm(shap_values, max_display=15, plot_size=None, show=False)
plt.title("SHAP Beeswarm — Direction & Magnitude per Play\n(top 15 features, positive = toward completion)",
          fontsize=11)
plt.tight_layout()
plt.savefig(f"{OUT_DIR}/shap_summary_beeswarm.png", dpi=150, bbox_inches="tight")
plt.close()
print(f"  Saved shap_summary_beeswarm.png")

# ── Plot C: Dependence plot — min_separation ──────────────────────────────────
sep_idx = list(X_test.columns).index("min_separation")
fig, ax = plt.subplots(figsize=(9, 6))
shap.plots.scatter(
    shap_values[:, "min_separation"],
    color=shap_values[:, "avg_separation"],   # colour by avg_separation for interaction
    ax=ax,
    show=False,
)
ax.set_xlabel("min_separation (yards)", fontsize=11)
ax.set_ylabel("SHAP value for min_separation\n(positive = toward completion)", fontsize=11)
ax.set_title("SHAP Dependence Plot — min_separation\n(coloured by avg_separation)", fontsize=12)
ax.axhline(0, color="grey", linewidth=0.8, linestyle="--")
plt.tight_layout()
fig.savefig(f"{OUT_DIR}/shap_dependence_separation.png", dpi=150, bbox_inches="tight")
plt.close(fig)
print(f"  Saved shap_dependence_separation.png")

# ─────────────────────────────────────────────────────────────────────────────
# STEP 3 — Local SHAP: waterfall plots for 3 specific plays
# ─────────────────────────────────────────────────────────────────────────────
print("\n" + "=" * 55)
print("STEP 3 — LOCAL SHAP WATERFALL PLOTS")
print("=" * 55)

# coverage_quality_score values for test-set plays
cqs_test = df_orig.loc[test_orig_idx, "coverage_quality_score"].reset_index(drop=True)
test_positions = np.arange(len(X_test))    # positional index into shap_values / X_test

best_pos    = int(cqs_test.idxmax())
worst_pos   = int(cqs_test.idxmin())
avg_pos     = int((cqs_test - 50).abs().idxmin())

def save_waterfall(pos, label, filename):
    sv   = shap_values[pos]
    cqs  = cqs_test.iloc[pos]
    prob = float(model.predict_proba(X_test.iloc[[pos]])[0, 1])

    fig, ax = plt.subplots(figsize=(11, 7))
    shap.plots.waterfall(sv, max_display=12, show=False)
    plt.title(
        f"SHAP Waterfall — {label}\n"
        f"Coverage Quality Score: {cqs:.1f}  |  "
        f"P(complete): {prob:.3f}  |  "
        f"Actual: {'Complete' if y_test.iloc[pos] == 1 else 'Incomplete'}",
        fontsize=11, pad=10
    )
    plt.tight_layout()
    plt.savefig(f"{OUT_DIR}/{filename}", dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  {label:<28}  CQS={cqs:.1f}  P(complete)={prob:.3f}  "
          f"Actual={'C' if y_test.iloc[pos]==1 else 'I'}  -> {filename}")

save_waterfall(best_pos,  "Best Defensive Play (highest CQS)",   "shap_waterfall_best.png")
save_waterfall(worst_pos, "Worst Defensive Play (lowest CQS)",   "shap_waterfall_worst.png")
save_waterfall(avg_pos,   "Most Average Play (CQS near 50)",     "shap_waterfall_average.png")

# ─────────────────────────────────────────────────────────────────────────────
# STEP 4 — Summary table: top 10 features by mean |SHAP|
# ─────────────────────────────────────────────────────────────────────────────
print("\n" + "=" * 70)
print("STEP 4 — TOP 10 FEATURES BY MEAN |SHAP VALUE|")
print("Direction: positive = pushes toward incompletion (good defense)")
print("           negative = pushes toward completion")
print("=" * 70)

sv_array   = shap_values.values                       # shape (n_test, n_features)
mean_abs   = np.abs(sv_array).mean(axis=0)
mean_dir   = sv_array.mean(axis=0)                    # natural direction: + = toward complete
mean_dir_flipped = -mean_dir                          # flip: + = toward incomplete

top10_idx  = np.argsort(mean_abs)[::-1][:10]
feat_names = list(X_test.columns)

print(f"\n  {'#':<3} {'Feature':<42} {'Mean |SHAP|':>12}  {'Avg Direction':>14}  {'Interpretation'}")
print(f"  {'-'*3} {'-'*42} {'-'*12}  {'-'*14}  {'-'*25}")
for rank, i in enumerate(top10_idx, 1):
    name   = feat_names[i]
    m_abs  = mean_abs[i]
    m_dir  = mean_dir_flipped[i]   # + = toward incomplete
    interp = "favors defense (incomplete)" if m_dir > 0 else "favors offense (complete)"
    direction_str = f"{m_dir:+.4f}"
    print(f"  {rank:<3} {name:<42} {m_abs:>12.4f}  {direction_str:>14}  {interp}")

print()
