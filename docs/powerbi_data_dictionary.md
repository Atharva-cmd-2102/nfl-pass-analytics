# NFL Pass Analytics Data Dictionary

This document explains the tables currently loaded into Power BI for the NFL Pass Analytics project.

It is designed to help with dashboard refinement, metric interpretation, and prompt handoff to another model.

## Model Summary

### Main Power BI Tables

| Table | Grain | Source | Purpose |
|------|------|------|------|
| `public.games` | One row per game | PostgreSQL `games` table | Game-level metadata |
| `public.plays` | One row per play | PostgreSQL `plays` table | Core play context and outcomes |
| `public.separation_metrics` | One row per play | PostgreSQL `separation_metrics` table | Aggregated receiver separation metrics |
| `public.reaction_metrics` | One row per defender-play | PostgreSQL `reaction_metrics` table | Defender reaction timing metrics |
| `public.vw_play_analysis` | One row per play | PostgreSQL view `vw_play_analysis` | Main BI-ready denormalized reporting table |
| `feature_table` | One row per play | Local CSV `data/features/feature_table.csv` | Advanced analytics and ML feature set |

### Practical Power BI Guidance

- `public.vw_play_analysis` is the main reporting table and is sufficient for most dashboard visuals.
- `feature_table` is the advanced table and likely powers `coverage_quality_score` and other ML-enhanced views.
- `public.plays`, `public.games`, `public.separation_metrics`, and `public.reaction_metrics` are the normalized source tables behind the reporting view.

---

## 1. `public.games`

**Grain:** one row per game

**Primary key:** `game_id`

| Column | Type | Description |
|------|------|------|
| `game_id` | integer | Unique game identifier |
| `season` | integer | NFL season year |
| `week` | integer | Regular-season week number |
| `game_date` | date/text | Date the game was played |
| `home_team_abbr` | text | Home team abbreviation |
| `visitor_team_abbr` | text | Away team abbreviation |

**Use cases**

- Weekly trend analysis
- Team-level comparisons
- Joining plays back to game metadata

---

## 2. `public.plays`

**Grain:** one row per play

**Primary key:** composite of `game_id`, `play_id`

**Foreign key:** `game_id -> games.game_id`

| Column | Type | Description |
|------|------|------|
| `game_id` | integer | Game identifier |
| `play_id` | integer | Play identifier within game |
| `quarter` | integer | Quarter number |
| `game_clock` | text | Clock time remaining in quarter |
| `down` | integer | Current down |
| `yards_to_go` | integer | Distance needed for a first down |
| `yardline_side` | text | Side of the field for the ball spot |
| `yardline_number` | integer | Yard-line number at snap |
| `possession_team` | text | Offense team abbreviation |
| `defensive_team` | text | Defense team abbreviation |
| `offense_formation` | text | Offensive formation at snap |
| `receiver_alignment` | text | Targeted receiver alignment |
| `route_of_targeted_receiver` | text | Route run by targeted receiver |
| `play_action` | text/bool-like | Whether play action was used |
| `dropback_type` | text | Quarterback dropback type |
| `dropback_distance` | numeric | Approximate dropback depth |
| `pass_result` | text | Pass result code such as `C`, `I`, `IN` |
| `pass_length` | text or numeric-like | Air-yards bucket or pass depth field from source data |
| `pass_location_type` | text | Throw location such as inside/outside box or left/right |
| `defenders_in_the_box` | integer | Number of defenders in the box |
| `team_coverage_man_zone` | text | High-level coverage family: man or zone |
| `team_coverage_type` | text | Specific coverage shell or type |
| `yards_gained` | integer | Yards gained on the play |
| `expected_points_added` | numeric | EPA for the play |
| `pre_snap_home_score` | integer | Home team score before snap |
| `pre_snap_visitor_score` | integer | Away team score before snap |
| `play_description` | text | Play-by-play description |

**Use cases**

- Situational football analysis
- Route, formation, down-and-distance visuals
- Coverage type and outcome breakdowns

---

## 3. `public.separation_metrics`

**Grain:** one row per play

**Primary key:** composite of `game_id`, `play_id`

**Foreign key:** `game_id`, `play_id -> plays`

| Column | Type | Description |
|------|------|------|
| `game_id` | integer | Game identifier |
| `play_id` | integer | Play identifier |
| `avg_separation` | numeric | Average distance between targeted receiver and nearest defender across tracked frames |
| `min_separation` | numeric | Tightest separation point during the play |
| `max_separation` | numeric | Most open point during the play |
| `avg_2nd_defender` | numeric | Average distance to the second-nearest defender |
| `receiver` | text | Name of the targeted receiver |

**Use cases**

- Open-vs-tight coverage analysis
- Receiver route effectiveness
- Completion vs separation visuals

---

## 4. `public.reaction_metrics`

**Grain:** one row per defender per play

**Primary key:** composite of `game_id`, `play_id`, `defender_id`

**Foreign key:** `game_id`, `play_id -> plays`

| Column | Type | Description |
|------|------|------|
| `game_id` | integer | Game identifier |
| `play_id` | integer | Play identifier |
| `defender_id` | integer | Defender player identifier |
| `defender_name` | text | Defender name |
| `baseline_speed` | numeric | Average defender speed before release, used as reaction baseline |
| `reaction_frame` | integer | First detected reaction frame |
| `reaction_time` | numeric | Time in seconds from release to detected reaction |
| `avg_distance_to_receiver` | numeric | Average distance from this defender to targeted receiver across play frames |

**Important note**

- This table is defender-grain, not play-grain.
- A single play can have multiple defenders in this table.
- `vw_play_analysis` reduces this to the nearest defender only.

**Use cases**

- Defender reaction speed analysis
- Nearest-defender timing analysis
- Defensive player benchmarking

---

## 5. `public.vw_play_analysis`

**Grain:** one row per play

**Source logic:** joins `games`, `plays`, `separation_metrics`, and the nearest relevant record from `reaction_metrics`

**Power BI role:** this is the main dashboard fact/view table

| Column | Type | Description |
|------|------|------|
| `season` | integer | Season year |
| `week` | integer | Week number |
| `game_date` | date/text | Date of game |
| `home_team_abbr` | text | Home team |
| `visitor_team_abbr` | text | Away team |
| `game_id` | integer | Game identifier |
| `play_id` | integer | Play identifier |
| `quarter` | integer | Quarter |
| `game_clock` | text | Time remaining in quarter |
| `down` | integer | Down |
| `yards_to_go` | integer | Distance to first down |
| `possession_team` | text | Offense |
| `defensive_team` | text | Defense |
| `offense_formation` | text | Offensive formation |
| `receiver_alignment` | text | Receiver alignment |
| `route_of_targeted_receiver` | text | Route of targeted receiver |
| `play_action` | text/bool-like | Play-action flag |
| `dropback_type` | text | Dropback type |
| `dropback_distance` | numeric | Dropback distance |
| `pass_result` | text | Pass result code |
| `pass_length` | text or numeric-like | Pass depth field |
| `pass_location_type` | text | Throw location type |
| `defenders_in_the_box` | integer | Box defenders |
| `team_coverage_man_zone` | text | Man/zone family |
| `team_coverage_type` | text | Specific coverage type |
| `yards_gained` | integer | Yards gained |
| `expected_points_added` | numeric | EPA |
| `pre_snap_home_score` | integer | Home score before play |
| `pre_snap_visitor_score` | integer | Away score before play |
| `play_description` | text | Text description of play |
| `yards_to_endzone` | integer | Derived field: distance from ball spot to opponent end zone |
| `field_zone` | text | Derived bucket: `Red Zone`, `Midfield`, `Own Territory` |
| `is_complete` | integer/binary | Derived flag: `1` if `pass_result = 'C'`, else `0` |
| `receiver` | text | Targeted receiver name |
| `avg_separation` | numeric | Average separation |
| `min_separation` | numeric | Minimum separation |
| `max_separation` | numeric | Maximum separation |
| `avg_2nd_defender` | numeric | Average distance to second-nearest defender |
| `nearest_defender` | text | Closest defender on average during the play |
| `nearest_defender_reaction_time` | numeric | Reaction time for nearest defender |
| `nearest_defender_baseline_speed` | numeric | Baseline speed for nearest defender |

**Derived logic in the view**

- `yards_to_endzone` is calculated from `yardline_side`, `yardline_number`, and `possession_team`
- `field_zone` is a categorical zone label derived from `yards_to_endzone`
- `is_complete` is a binary flag built from `pass_result`
- nearest defender is chosen from `reaction_metrics` using lowest `avg_distance_to_receiver`

**Why this table matters**

- It already combines the most dashboard-friendly fields into one play-level dataset.
- It supports most team, route, formation, coverage, down, and field-position visuals without needing Power BI-side joins.

---

## 6. `feature_table`

**Source:** `data/features/feature_table.csv`

**Grain:** one row per play

**Purpose:** advanced analytics and ML-ready feature set built on top of play, separation, and defender-reaction data

### 6.1 Core Identifiers and Game Metadata

| Column | Type | Description |
|------|------|------|
| `game_id` | integer | Game identifier |
| `season` | integer | Season year |
| `week` | integer | Week number |
| `game_date` | date/text | Date of game |
| `game_time_eastern` | text | Scheduled game time |
| `home_team_abbr` | text | Home team |
| `visitor_team_abbr` | text | Away team |
| `play_id` | integer | Play identifier |
| `play_description` | text | Description of play |
| `quarter` | integer | Quarter |
| `game_clock` | text | Clock time in quarter |

### 6.2 Situational Football Fields

| Column | Type | Description |
|------|------|------|
| `down` | integer | Current down |
| `yards_to_go` | integer | Distance to first down |
| `possession_team` | text | Offense |
| `defensive_team` | text | Defense |
| `yardline_side` | text | Side of the field |
| `yardline_number` | integer | Yard-line number |
| `pre_snap_home_score` | integer | Home score before play |
| `pre_snap_visitor_score` | integer | Away score before play |
| `play_nullified_by_penalty` | text | Whether play was nullified by penalty |

### 6.3 Pass Context and Outcome Fields

| Column | Type | Description |
|------|------|------|
| `pass_result` | text | Pass result code |
| `pass_length` | numeric-like | Pass depth or air-yards field |
| `offense_formation` | text | Offensive formation |
| `receiver_alignment` | text | Receiver alignment |
| `route_of_targeted_receiver` | text | Route run by targeted receiver |
| `play_action` | bool/text | Play-action flag |
| `dropback_type` | text | Dropback type |
| `dropback_distance` | numeric | Dropback distance |
| `pass_location_type` | text | Throw location type |
| `defenders_in_the_box` | integer | Number of defenders in the box |
| `team_coverage_man_zone` | text | Man/zone coverage family |
| `team_coverage_type` | text | Specific coverage shell/type |
| `penalty_yards` | numeric | Penalty yards on play, if any |
| `pre_penalty_yards_gained` | numeric | Yards gained before penalty effects |
| `yards_gained` | integer | Net yards gained |
| `expected_points` | numeric | Expected points before the play |
| `expected_points_added` | numeric | EPA on the play |
| `pre_snap_home_team_win_probability` | numeric | Home win probability before the play |
| `pre_snap_visitor_team_win_probability` | numeric | Away win probability before the play |
| `home_team_win_probability_added` | numeric | Change in home win probability due to play |
| `visitor_team_win_probility_added` | numeric | Change in away win probability due to play |

### 6.4 Separation Features

| Column | Type | Description |
|------|------|------|
| `avg_separation` | numeric | Average nearest-defender separation |
| `min_separation` | numeric | Minimum separation |
| `max_separation` | numeric | Maximum separation |
| `avg_2nd_defender` | numeric | Average second-nearest-defender distance |
| `receiver` | text | Targeted receiver |

### 6.5 Nearest Defender / Reaction Features

| Column | Type | Description |
|------|------|------|
| `nearest_defender_id` | integer | Identifier of nearest defender |
| `nearest_defender_name` | text | Name of nearest defender |
| `nearest_baseline_speed` | numeric | Nearest defender baseline speed |
| `nearest_reaction_frame` | numeric/integer | Nearest defender reaction frame |
| `nearest_reaction_time` | numeric | Nearest defender reaction time in seconds |
| `nearest_avg_dist_to_receiver` | numeric | Average distance from nearest defender to receiver |

### 6.6 Modeling / Engineered Features

| Column | Type | Description |
|------|------|------|
| `is_complete` | integer/binary | Completion flag |
| `is_third_down` | integer/binary | Flag for third-down plays |
| `yards_to_go_log` | numeric | Log-transformed `yards_to_go` |
| `separation_range` | numeric | `max_separation - min_separation` |
| `coverage_quality_score` | numeric | ML-derived defensive difficulty score; higher generally means harder to complete against |

**Important note**

- `feature_table` is not just a copy of `vw_play_analysis`.
- It adds several advanced variables used for ML, clustering, SHAP analysis, and coverage-quality scoring.
- The column name `visitor_team_win_probility_added` contains a spelling typo inherited from the current file and should be treated as-is unless renamed in a future cleanup.

---

## Table Relationship Summary

| From | To | Relationship | Notes |
|------|------|------|------|
| `games.game_id` | `plays.game_id` | one-to-many | One game has many plays |
| `plays.(game_id, play_id)` | `separation_metrics.(game_id, play_id)` | one-to-one-ish | Only plays with valid separation output appear |
| `plays.(game_id, play_id)` | `reaction_metrics.(game_id, play_id)` | one-to-many | One play can have multiple defenders |
| `plays + games + separation_metrics + nearest reaction_metrics` | `vw_play_analysis` | denormalized view | Main Power BI reporting source |
| `vw_play_analysis` | `feature_table` | conceptually aligned at play grain | `feature_table` extends the reporting data with ML features |

---

## Which Table Should Be Used For What

| Need | Best table |
|------|------|
| Most dashboard visuals | `public.vw_play_analysis` |
| Team, route, formation, down, field-zone views | `public.vw_play_analysis` |
| Raw play context only | `public.plays` |
| Game-level metadata | `public.games` |
| Separation-only analysis | `public.separation_metrics` |
| Defender reaction benchmarking | `public.reaction_metrics` |
| Coverage quality score / ML features | `feature_table` |

---

## Suggested Prompt Context For Dashboard Polishing

If you paste this into another model, the shortest useful framing is:

> I have a Power BI dashboard for NFL pass-play analytics. My main table is `public.vw_play_analysis`, a play-level denormalized view built from `games`, `plays`, `separation_metrics`, and the nearest defender record from `reaction_metrics`. I also have a separate `feature_table` with ML-derived fields like `coverage_quality_score`, `separation_range`, `is_third_down`, and nearest-defender features. Help me improve chart selection, KPI design, layout, narrative flow, drill-through ideas, and which fields should drive each page.

