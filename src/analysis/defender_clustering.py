"""
Defender Coverage Archetype Clustering
=======================================
Aggregate plays to defender season level, then use K-Means to identify
coverage archetypes from physical and performance features.

Input  : data/features/feature_table.csv
Outputs: data/features/defender_clusters.csv
         data/features/cluster_elbow.png
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec

from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

RANDOM_STATE = 42

# ─────────────────────────────────────────────────────────────────────────────
# 1.  Load + aggregate to defender season level
# ─────────────────────────────────────────────────────────────────────────────
df = pd.read_csv("data/features/feature_table.csv")

# Drop plays with no identified nearest defender
df = df.dropna(subset=["nearest_defender_name"])

# Man-coverage binary per play
df["is_man"] = (df["team_coverage_man_zone"] == "MAN_COVERAGE").astype(float)

# Reaction detected flag (already in feature table from score script)
df["reaction_detected"] = df["reaction_detected"] if "reaction_detected" in df.columns \
    else df["nearest_reaction_time"].notna().astype(float)

# ── Aggregate ─────────────────────────────────────────────────────────────────
agg = (
    df.groupby("nearest_defender_name")
    .agg(
        plays                        = ("nearest_defender_name", "count"),
        baseline_speed               = ("nearest_baseline_speed",        "mean"),
        reaction_time                = ("nearest_reaction_time",          "mean"),
        avg_dist_to_receiver         = ("nearest_avg_dist_to_receiver",   "mean"),
        avg_separation               = ("avg_separation",                 "mean"),
        min_separation               = ("min_separation",                 "mean"),
        separation_range             = ("separation_range",               "mean"),
        coverage_quality_score       = ("coverage_quality_score",         "mean"),
        man_coverage_rate            = ("is_man",                         "mean"),
        reaction_detection_rate      = ("reaction_detected",              "mean"),
    )
    .reset_index()
    .rename(columns={"nearest_defender_name": "defender_name"})
)

# Man coverage binary: 1 if majority of plays were man coverage
agg["man_coverage"] = (agg["man_coverage_rate"] > 0.5).astype(int)

# Filter to defenders with 30+ plays
agg = agg[agg["plays"] >= 30].reset_index(drop=True)
print(f"Defenders qualifying (>= 30 plays): {len(agg)}")

# ─────────────────────────────────────────────────────────────────────────────
# 2.  Features for clustering
# ─────────────────────────────────────────────────────────────────────────────
CLUSTER_FEATURES = [
    "baseline_speed",
    "reaction_time",
    "avg_dist_to_receiver",
    "avg_separation",
    "min_separation",
    "separation_range",
    "coverage_quality_score",
    "man_coverage_rate",
]

X_raw = agg[CLUSTER_FEATURES].values
scaler = StandardScaler()
X = scaler.fit_transform(X_raw)

print(f"Clustering on {len(CLUSTER_FEATURES)} features: {CLUSTER_FEATURES}")

# ─────────────────────────────────────────────────────────────────────────────
# 3.  Elbow + silhouette sweep k=2..7
# ─────────────────────────────────────────────────────────────────────────────
K_RANGE    = range(2, 8)
inertias   = []
sil_scores = []

for k in K_RANGE:
    km = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=20)
    labels = km.fit_predict(X)
    inertias.append(km.inertia_)
    sil_scores.append(silhouette_score(X, labels))
    print(f"  k={k}  inertia={km.inertia_:,.1f}  silhouette={sil_scores[-1]:.4f}")

# Optimal k = highest silhouette score
optimal_k = list(K_RANGE)[int(np.argmax(sil_scores))]
print(f"\nOptimal k (highest silhouette): {optimal_k}")

# ─────────────────────────────────────────────────────────────────────────────
# 4.  Elbow plot — two panels
# ─────────────────────────────────────────────────────────────────────────────
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
fig.suptitle("K-Means Cluster Selection: Elbow + Silhouette", fontsize=13, fontweight="bold")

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
fig.savefig("data/features/cluster_elbow.png", dpi=150)
print("Saved data/features/cluster_elbow.png")

# ─────────────────────────────────────────────────────────────────────────────
# 5.  Final K-Means with optimal k
# ─────────────────────────────────────────────────────────────────────────────
km_final = KMeans(n_clusters=optimal_k, random_state=RANDOM_STATE, n_init=50)
agg["cluster"] = km_final.fit_predict(X)

# Cluster sizes
print("\n" + "=" * 65)
print(f"FINAL MODEL: k={optimal_k}")
print("=" * 65)
print("Cluster sizes:")
for c in range(optimal_k):
    n = (agg["cluster"] == c).sum()
    print(f"  Cluster {c}: {n} defenders")

# ─────────────────────────────────────────────────────────────────────────────
# 6.  Centroids in original units
# ─────────────────────────────────────────────────────────────────────────────
centroids_scaled   = km_final.cluster_centers_
centroids_original = scaler.inverse_transform(centroids_scaled)
centroid_df        = pd.DataFrame(centroids_original, columns=CLUSTER_FEATURES)
centroid_df.index.name = "cluster"

# Add cluster size and avg coverage quality score
centroid_df["n_defenders"]           = [int((agg["cluster"] == c).sum()) for c in range(optimal_k)]
centroid_df["avg_coverage_score"]    = [agg[agg["cluster"] == c]["coverage_quality_score"].mean()
                                         for c in range(optimal_k)]

# Re-order for readability
display_cols = ["n_defenders", "coverage_quality_score", "baseline_speed",
                "reaction_time", "avg_dist_to_receiver",
                "avg_separation", "min_separation", "separation_range", "man_coverage_rate"]
centroid_display = centroid_df[display_cols].copy()
centroid_display["man_coverage_rate"] = centroid_display["man_coverage_rate"].round(3)

print("\nCluster Centroids (original units):")
print(f"{'':>3} {'N':>4}  {'CovScore':>9}  {'BaseSpd':>8}  {'RxnTime':>8}  "
      f"{'AvgDist':>8}  {'AvgSep':>7}  {'MinSep':>7}  {'SepRng':>7}  {'ManPct':>7}")
print("-" * 80)
for i, row in centroid_display.iterrows():
    print(f"  {i}  {int(row.n_defenders):>4}  {row.coverage_quality_score:>9.2f}  "
          f"{row.baseline_speed:>8.3f}  {row.reaction_time:>8.3f}  "
          f"{row.avg_dist_to_receiver:>8.2f}  {row.avg_separation:>7.2f}  "
          f"{row.min_separation:>7.2f}  {row.separation_range:>7.2f}  "
          f"{row.man_coverage_rate*100:>6.1f}%")

# ─────────────────────────────────────────────────────────────────────────────
# 7.  Top 10 defenders per cluster by coverage_quality_score
# ─────────────────────────────────────────────────────────────────────────────
print()
for c in range(optimal_k):
    cluster_df = (
        agg[agg["cluster"] == c]
        .sort_values("coverage_quality_score", ascending=False)
    )
    print("=" * 65)
    print(f"CLUSTER {c}  --  n={len(cluster_df)}  "
          f"avg_score={cluster_df['coverage_quality_score'].mean():.1f}  "
          f"avg_man={cluster_df['man_coverage_rate'].mean()*100:.0f}% man coverage")
    print("Top 10 by Coverage Quality Score:")
    print(f"  {'Defender':<28} {'Plays':>6}  {'CovScore':>9}  {'RxnTime':>8}  "
          f"{'MinSep':>7}  {'ManPct':>7}")
    print(f"  {'-'*28}  {'-'*6}  {'-'*9}  {'-'*8}  {'-'*7}  {'-'*7}")
    for _, row in cluster_df.head(10).iterrows():
        print(f"  {row.defender_name:<28} {int(row.plays):>6}  "
              f"{row.coverage_quality_score:>9.1f}  {row.reaction_time:>8.3f}  "
              f"{row.min_separation:>7.2f}  {row.man_coverage_rate*100:>6.1f}%")
    print()

# ─────────────────────────────────────────────────────────────────────────────
# 8.  Save defender-level table with cluster assignments
# ─────────────────────────────────────────────────────────────────────────────
out_cols = [
    "defender_name", "cluster", "plays",
    "coverage_quality_score", "baseline_speed", "reaction_time",
    "avg_dist_to_receiver", "avg_separation", "min_separation",
    "separation_range", "man_coverage", "man_coverage_rate",
    "reaction_detection_rate",
]
agg[out_cols].sort_values(["cluster", "coverage_quality_score"], ascending=[True, False]) \
             .to_csv("data/features/defender_clusters.csv", index=False)
print("Saved data/features/defender_clusters.csv")
print(f"  Columns: {out_cols}")
print(f"  Rows:    {len(agg)}")
