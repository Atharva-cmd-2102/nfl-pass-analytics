"""
Analysis: Does min_separation rank differ by pass depth?
Does reaction time importance rise when pass length is controlled?

Approach:
  1. Bucket pass_length into short / medium / deep tertiles
  2. Descriptive stats per bucket (completion rate, separation distributions,
     point-biserial correlation of key features with is_complete)
  3. Train a separate XGBoost model per bucket; compare feature importance
     ranks for min_separation and nearest_reaction_time across buckets
  4. Four-panel figure saved to data/features/depth_analysis.png
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec

from scipy import stats
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score
from xgboost import XGBClassifier

# ─────────────────────────────────────────────────────────────────────────────
# 1. Load + replicate preprocessing from train_completion_model.py
# ─────────────────────────────────────────────────────────────────────────────
df = pd.read_csv("data/features/feature_table.csv")

# Impute reaction time + flag
p95 = df["nearest_reaction_time"].quantile(0.95)
df["reaction_detected"]            = df["nearest_reaction_time"].notna().astype(int)
df["nearest_reaction_time"]        = df["nearest_reaction_time"].fillna(p95)
df["nearest_baseline_speed"]       = df["nearest_baseline_speed"].fillna(df["nearest_baseline_speed"].median())
df["nearest_reaction_frame"]       = df["nearest_reaction_frame"].fillna(df["nearest_reaction_frame"].median())
df["nearest_avg_dist_to_receiver"] = df["nearest_avg_dist_to_receiver"].fillna(df["nearest_avg_dist_to_receiver"].median())

user_drops = ["pass_result", "penalty_yards", "yardline_side", "receiver", "game_id", "play_id"]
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
            "team_coverage_man_zone", "offense_formation",
            "receiver_alignment", "dropback_type", "pass_location_type"]
df = pd.get_dummies(df, columns=ohe_cols, drop_first=False)

# ─────────────────────────────────────────────────────────────────────────────
# 2. Bucket pass_length into short / medium / deep (tertile cuts)
# ─────────────────────────────────────────────────────────────────────────────
p33 = df["pass_length"].quantile(1/3)
p67 = df["pass_length"].quantile(2/3)
print(f"Tertile cuts -- short: <={p33:.0f} yds | medium: {p33+1:.0f}-{p67:.0f} yds | deep: >{p67:.0f} yds\n")

def bucket(x):
    if x <= p33:   return "Short"
    elif x <= p67: return "Medium"
    else:          return "Deep"

df["depth_bucket"] = df["pass_length"].apply(bucket)
BUCKETS = ["Short", "Medium", "Deep"]

# ─────────────────────────────────────────────────────────────────────────────
# 3. Descriptive stats per bucket
# ─────────────────────────────────────────────────────────────────────────────
print("=" * 68)
print(f"{'Bucket':<10} {'N':>6} {'Comp%':>7} {'AvgSep':>8} {'MinSep':>8} "
      f"{'r(minSep,C)':>12} {'r(rxnT,C)':>10}")
print("-" * 68)

desc_rows = []
for bkt in BUCKETS:
    sub = df[df["depth_bucket"] == bkt]
    n          = len(sub)
    comp_pct   = sub["is_complete"].mean() * 100
    avg_sep    = sub["avg_separation"].mean()
    min_sep    = sub["min_separation"].mean()

    r_sep, p_sep = stats.pointbiserialr(sub["is_complete"], sub["min_separation"])
    r_rxn, p_rxn = stats.pointbiserialr(sub["is_complete"], sub["nearest_reaction_time"])

    print(f"{bkt:<10} {n:>6,} {comp_pct:>6.1f}%  {avg_sep:>7.2f}  {min_sep:>7.2f}  "
          f"{r_sep:>+.4f}{'*' if p_sep<0.05 else ' ':1}  {r_rxn:>+.4f}{'*' if p_rxn<0.05 else ' ':1}")
    desc_rows.append(dict(bucket=bkt, n=n, comp_pct=comp_pct,
                          avg_sep=avg_sep, min_sep_mean=min_sep,
                          r_sep=r_sep, r_rxn=r_rxn))

print("-" * 68)
print("* = p < 0.05  |  r = point-biserial correlation with is_complete")
print()

# ─────────────────────────────────────────────────────────────────────────────
# 4. Per-bucket XGBoost models + feature importance ranks
# ─────────────────────────────────────────────────────────────────────────────
TARGET    = "is_complete"
FEAT_COLS = [c for c in df.columns if c not in [TARGET, "depth_bucket", "pass_length"]]

FEATURES_OF_INTEREST = ["min_separation", "nearest_reaction_time",
                         "avg_separation", "nearest_avg_dist_to_receiver",
                         "nearest_baseline_speed", "reaction_detected"]

bucket_results = {}
print("=" * 68)
print("Per-bucket XGBoost models")
print("=" * 68)

for bkt in BUCKETS:
    sub = df[df["depth_bucket"] == bkt].copy()
    X   = sub[FEAT_COLS]
    y   = sub[TARGET]

    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )

    spw = (y_tr == 0).sum() / (y_tr == 1).sum()
    mdl = XGBClassifier(
        n_estimators=300, max_depth=4, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8,
        scale_pos_weight=spw, eval_metric="logloss",
        random_state=42, n_jobs=-1, verbosity=0,
    )
    mdl.fit(X_tr, y_tr, eval_set=[(X_te, y_te)], verbose=False)

    auc = roc_auc_score(y_te, mdl.predict_proba(X_te)[:, 1])

    imp = pd.Series(mdl.feature_importances_, index=FEAT_COLS).sort_values(ascending=False)
    ranks = {feat: int(imp.index.get_loc(feat)) + 1 if feat in imp.index else None
             for feat in FEATURES_OF_INTEREST}

    bucket_results[bkt] = dict(auc=auc, importance=imp, ranks=ranks, n=len(sub))

    print(f"\n[{bkt}]  N={len(sub):,}  AUC={auc:.4f}")
    print(f"  {'Feature':<36} {'Importance':>10}  {'Rank':>5}")
    print(f"  {'-'*36}  {'-'*10}  {'-'*5}")
    for feat in FEATURES_OF_INTEREST:
        if feat in imp.index:
            print(f"  {feat:<36} {imp[feat]:>10.5f}  #{ranks[feat]:<4}")

print()

# ─────────────────────────────────────────────────────────────────────────────
# 5. Rank summary table
# ─────────────────────────────────────────────────────────────────────────────
print("=" * 68)
print("Feature rank comparison across depth buckets")
print(f"{'Feature':<36} {'Short':>7} {'Medium':>8} {'Deep':>6}")
print("-" * 68)
for feat in FEATURES_OF_INTEREST:
    ranks = [bucket_results[b]["ranks"][feat] for b in BUCKETS]
    print(f"{feat:<36} {'#'+str(ranks[0]):>7} {'#'+str(ranks[1]):>8} {'#'+str(ranks[2]):>6}")
print()

# ─────────────────────────────────────────────────────────────────────────────
# 6. Four-panel figure
# ─────────────────────────────────────────────────────────────────────────────
fig = plt.figure(figsize=(16, 13))
gs  = gridspec.GridSpec(2, 2, hspace=0.38, wspace=0.32)

colors = {"Short": "#2196F3", "Medium": "#FF9800", "Deep": "#4CAF50"}

# Panel A — Completion rate and mean min_separation per bucket
ax_a = fig.add_subplot(gs[0, 0])
desc = pd.DataFrame(desc_rows).set_index("bucket").loc[BUCKETS]
x = np.arange(len(BUCKETS))
bars = ax_a.bar(x, desc["comp_pct"],
                color=[colors[b] for b in BUCKETS], alpha=0.85, edgecolor="white", width=0.5)
ax_a.set_xticks(x); ax_a.set_xticklabels(BUCKETS, fontsize=11)
ax_a.set_ylabel("Completion %", fontsize=10)
ax_a.set_ylim(0, 100)
ax_a.set_title("A — Completion Rate by Depth", fontsize=12, fontweight="bold")
for bar, val in zip(bars, desc["comp_pct"]):
    ax_a.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1.5,
              f"{val:.1f}%", ha="center", va="bottom", fontsize=10)

ax_a2 = ax_a.twinx()
ax_a2.plot(x, desc["min_sep_mean"], "k--o", linewidth=1.8, markersize=7, label="Mean min_sep")
ax_a2.set_ylabel("Mean min_separation (yds)", fontsize=10)
ax_a2.legend(loc="upper right", fontsize=9)

# Panel B — Point-biserial r of min_separation and reaction_time per bucket
ax_b = fig.add_subplot(gs[0, 1])
r_sep_vals = [desc.loc[b, "r_sep"] for b in BUCKETS]
r_rxn_vals = [desc.loc[b, "r_rxn"] for b in BUCKETS]
width = 0.32
ax_b.bar(x - width/2, r_sep_vals, width, label="min_separation",
         color="#1565C0", alpha=0.85, edgecolor="white")
ax_b.bar(x + width/2, r_rxn_vals, width, label="nearest_reaction_time",
         color="#E53935", alpha=0.85, edgecolor="white")
ax_b.axhline(0, color="black", linewidth=0.8, linestyle="--")
ax_b.set_xticks(x); ax_b.set_xticklabels(BUCKETS, fontsize=11)
ax_b.set_ylabel("Point-biserial r with is_complete", fontsize=10)
ax_b.set_title("B — Correlation with Completion\nby Depth Bucket", fontsize=12, fontweight="bold")
ax_b.legend(fontsize=9)
for xi, (rs, rr) in enumerate(zip(r_sep_vals, r_rxn_vals)):
    ax_b.text(xi - width/2, rs + (0.003 if rs >= 0 else -0.007),
              f"{rs:.3f}", ha="center", va="bottom", fontsize=8)
    ax_b.text(xi + width/2, rr + (0.003 if rr >= 0 else -0.007),
              f"{rr:.3f}", ha="center", va="bottom", fontsize=8)

# Panel C — XGBoost feature importance rank for key features across buckets
ax_c = fig.add_subplot(gs[1, 0])
tracked = ["min_separation", "nearest_reaction_time", "nearest_avg_dist_to_receiver"]
markers = {"min_separation": "o", "nearest_reaction_time": "s",
           "nearest_avg_dist_to_receiver": "^"}
line_colors = {"min_separation": "#1565C0", "nearest_reaction_time": "#E53935",
               "nearest_avg_dist_to_receiver": "#388E3C"}

for feat in tracked:
    ranks = [bucket_results[b]["ranks"][feat] for b in BUCKETS]
    ax_c.plot(BUCKETS, ranks, marker=markers[feat], linewidth=2, markersize=9,
              color=line_colors[feat],
              label=feat.replace("nearest_", "").replace("_", " "))

ax_c.invert_yaxis()
ax_c.set_ylabel("Importance Rank (lower = more important)", fontsize=10)
ax_c.set_title("C — Feature Importance Rank\nAcross Depth Buckets", fontsize=12, fontweight="bold")
ax_c.legend(fontsize=9)
ax_c.grid(axis="y", alpha=0.3)

# Panel D — Top-10 feature importances for each bucket side-by-side
ax_d = fig.add_subplot(gs[1, 1])
top_n = 10
all_top = set()
for bkt in BUCKETS:
    all_top.update(bucket_results[bkt]["importance"].head(top_n).index.tolist())

feat_order = (
    pd.DataFrame({bkt: bucket_results[bkt]["importance"] for bkt in BUCKETS})
    .loc[list(all_top)]
    .fillna(0)
    .mean(axis=1)
    .sort_values(ascending=False)
    .head(top_n)
    .index.tolist()
)

imp_data = pd.DataFrame(
    {bkt: bucket_results[bkt]["importance"].reindex(feat_order).fillna(0) for bkt in BUCKETS},
    index=feat_order
)

bar_width = 0.25
x2 = np.arange(len(feat_order))
for i, bkt in enumerate(BUCKETS):
    ax_d.bar(x2 + i * bar_width, imp_data[bkt],
             bar_width, label=bkt, color=list(colors.values())[i],
             alpha=0.85, edgecolor="white")

ax_d.set_xticks(x2 + bar_width)
ax_d.set_xticklabels(
    [f.replace("route_of_targeted_receiver_", "route_")
      .replace("team_coverage_man_zone_", "cov_zone_")
      .replace("team_coverage_type_", "cov_type_")
      .replace("offense_formation_", "form_")
      .replace("nearest_", "")
      .replace("_", " ")
     for f in feat_order],
    rotation=40, ha="right", fontsize=8
)
ax_d.set_ylabel("Importance (gain)", fontsize=10)
ax_d.set_title("D — Top-10 Feature Importance\nper Depth Bucket", fontsize=12, fontweight="bold")
ax_d.legend(fontsize=9)

fig.suptitle("Pass Completion: Separation & Reaction Time Analysis by Pass Depth",
             fontsize=14, fontweight="bold", y=1.01)

out_path = "data/features/depth_analysis.png"
fig.savefig(out_path, dpi=150, bbox_inches="tight")
print(f"Figure saved to {out_path}")
