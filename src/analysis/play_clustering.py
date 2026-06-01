"""
Play-Level Coverage Situation Archetype Clustering
===================================================
Cluster pass plays into coverage situation archetypes using separation,
reaction time, pass depth, and coverage quality features.

Input  : data/features/feature_table.csv
Outputs: data/features/play_clusters.csv
         data/features/play_cluster_elbow.png
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

RANDOM_STATE = 42

# ─────────────────────────────────────────────────────────────────────────────
# 1.  Load + filter
# ─────────────────────────────────────────────────────────────────────────────
df = pd.read_csv("data/features/feature_table.csv")
print(f"Loaded: {df.shape[0]:,} rows")

CLUSTER_FEATURES = [
    "avg_separation",
    "min_separation",
    "max_separation",
    "separation_range",
    "nearest_reaction_time",
    "nearest_baseline_speed",
    "nearest_avg_dist_to_receiver",
    "pass_length",
    "is_third_down",
    "coverage_quality_score",
]

# Drop rows with any nulls in cluster features (the 504 reaction-time nulls)
df_clean = df.dropna(subset=CLUSTER_FEATURES).reset_index(drop=True)
print(f"After dropping nulls: {len(df_clean):,} rows (dropped {len(df) - len(df_clean):,})")

# ─────────────────────────────────────────────────────────────────────────────
# 2.  Scale
# ─────────────────────────────────────────────────────────────────────────────
X_raw = df_clean[CLUSTER_FEATURES].values
scaler = StandardScaler()
X = scaler.fit_transform(X_raw)

# ─────────────────────────────────────────────────────────────────────────────
# 3.  K-Means sweep k=2..8
# ─────────────────────────────────────────────────────────────────────────────
K_RANGE    = range(2, 9)
inertias   = []
sil_scores = []

print("\nK-Means sweep:")
for k in K_RANGE:
    km = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=20)
    labels = km.fit_predict(X)
    inertias.append(km.inertia_)
    sil_scores.append(silhouette_score(X, labels))
    print(f"  k={k}  inertia={km.inertia_:>10,.1f}  silhouette={sil_scores[-1]:.4f}")

optimal_k = list(K_RANGE)[int(np.argmax(sil_scores))]
print(f"\nOptimal k (highest silhouette): {optimal_k}")

# ─────────────────────────────────────────────────────────────────────────────
# 4.  Elbow + silhouette plot
# ─────────────────────────────────────────────────────────────────────────────
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
fig.suptitle("Play Cluster Selection: Elbow + Silhouette", fontsize=13, fontweight="bold")

ks = list(K_RANGE)
ax1.plot(ks, inertias, "bo-", linewidth=2, markersize=8)
ax1.axvline(optimal_k, color="red", linestyle="--", linewidth=1.5,
            label=f"Optimal k={optimal_k}")
ax1.set_xlabel("Number of Clusters (k)", fontsize=11)
ax1.set_ylabel("Inertia (within-cluster SS)", fontsize=11)
ax1.set_title("Elbow Curve", fontsize=12)
ax1.set_xticks(ks)
ax1.legend(fontsize=10)
ax1.grid(alpha=0.3)

ax2.plot(ks, sil_scores, "go-", linewidth=2, markersize=8)
ax2.axvline(optimal_k, color="red", linestyle="--", linewidth=1.5,
            label=f"Optimal k={optimal_k}")
ax2.set_xlabel("Number of Clusters (k)", fontsize=11)
ax2.set_ylabel("Silhouette Score", fontsize=11)
ax2.set_title("Silhouette Score", fontsize=12)
ax2.set_xticks(ks)
ax2.legend(fontsize=10)
ax2.grid(alpha=0.3)

plt.tight_layout()
fig.savefig("data/features/play_cluster_elbow.png", dpi=150)
print("Saved data/features/play_cluster_elbow.png")

# ─────────────────────────────────────────────────────────────────────────────
# 5.  Final K-Means
# ─────────────────────────────────────────────────────────────────────────────
km_final = KMeans(n_clusters=optimal_k, random_state=RANDOM_STATE, n_init=50)
df_clean["cluster"] = km_final.fit_predict(X)

print(f"\n{'='*70}")
print(f"FINAL MODEL: k={optimal_k}")
print(f"{'='*70}")
print("\nCluster sizes:")
size_series = df_clean["cluster"].value_counts().sort_index()
for c, n in size_series.items():
    print(f"  Cluster {c}: {n:,} plays ({n/len(df_clean)*100:.1f}%)")

# ─────────────────────────────────────────────────────────────────────────────
# 6.  Per-cluster profile
# ─────────────────────────────────────────────────────────────────────────────
# Centroid in original units
centroids_orig = pd.DataFrame(
    scaler.inverse_transform(km_final.cluster_centers_),
    columns=CLUSTER_FEATURES
)

FEAT_DISPLAY = {
    "avg_separation":             "Avg Separation (yds)",
    "min_separation":             "Min Separation (yds)",
    "max_separation":             "Max Separation (yds)",
    "separation_range":           "Separation Range (yds)",
    "nearest_reaction_time":      "Nearest Reaction Time (s)",
    "nearest_baseline_speed":     "Nearest Baseline Speed (yds/s)",
    "nearest_avg_dist_to_receiver": "Nearest Avg Dist to Receiver (yds)",
    "pass_length":                "Pass Length (yds)",
    "is_third_down":              "3rd Down Rate",
    "coverage_quality_score":     "Coverage Quality Score",
}

print()
for c in range(optimal_k):
    sub = df_clean[df_clean["cluster"] == c]
    n   = len(sub)
    comp_rate = sub["is_complete"].mean() * 100

    print(f"{'='*70}")
    print(f"CLUSTER {c}  |  n={n:,} plays  |  Completion Rate: {comp_rate:.1f}%")
    print(f"{'-'*70}")

    # Mean feature values
    print("  Feature Means (original units):")
    for feat, label in FEAT_DISPLAY.items():
        val = centroids_orig.loc[c, feat]
        if feat == "is_third_down":
            print(f"    {label:<40} {val*100:>6.1f}%")
        elif feat in ("coverage_quality_score", "pass_length"):
            print(f"    {label:<40} {val:>7.2f}")
        else:
            print(f"    {label:<40} {val:>7.3f}")

    # Top 5 routes
    routes = (
        sub["route_of_targeted_receiver"]
        .dropna()
        .value_counts()
        .head(5)
    )
    print(f"\n  Top 5 Routes:")
    for route, cnt in routes.items():
        pct = cnt / n * 100
        bar = "#" * int(pct / 2)
        print(f"    {route:<12} {cnt:>5,}  ({pct:>5.1f}%)  {bar}")

    # Top 5 coverage schemes
    coverages = (
        sub["team_coverage_type"]
        .dropna()
        .value_counts()
        .head(5)
    )
    print(f"\n  Top 5 Coverage Schemes:")
    for cov, cnt in coverages.items():
        pct = cnt / n * 100
        bar = "#" * int(pct / 2)
        print(f"    {cov:<18} {cnt:>5,}  ({pct:>5.1f}%)  {bar}")

    print()

# ─────────────────────────────────────────────────────────────────────────────
# 7.  Save
# ─────────────────────────────────────────────────────────────────────────────
save_cols = [
    "cluster",
    "game_id", "play_id",
    "is_complete", "pass_length", "down",
    "route_of_targeted_receiver", "team_coverage_type",
] + CLUSTER_FEATURES

# game_id and play_id may have been dropped in prior preprocessing — use available cols
available = [c for c in save_cols if c in df_clean.columns]
df_clean[available].to_csv("data/features/play_clusters.csv", index=False)
print(f"Saved data/features/play_clusters.csv")
print(f"  Rows: {len(df_clean):,}  |  Columns: {len(available)}")
