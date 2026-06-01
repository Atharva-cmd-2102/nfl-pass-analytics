# Job Description: NFL Pass Analytics Platform — Full-Stack Data Engineer

## Role Overview

We are seeking a Full-Stack Data Engineer to own and extend the **NFL Pass Analytics Platform**, a production-grade system that processes terabytes of player tracking data to generate real-time insights into offensive execution, defensive coverage quality, and play-level prediction models. You will work across the entire data lifecycle: from raw NFL tracking data ingestion through feature engineering, machine learning model development, cloud deployment, and stakeholder-facing analytics dashboards.

This role demands expertise in data pipelines, Python-based feature engineering, machine learning model development and optimization, and cloud data warehouse architecture. You'll report directly to the Analytics Director and collaborate with coaches, scouts, and front-office decision-makers who rely on your models for strategic recommendations.

---

## Responsibilities

### Data Pipeline & Infrastructure (40%)
- **Maintain and extend the Medallion Architecture pipeline** (Bronze → Silver → Gold layers) running on Databricks and Delta Lake, currently processing 18 weeks of 2023 NFL data (~50M tracking frames per week)
- **Optimize data ingestion** from the NFL Big Data Bowl schema (36 tracking CSVs, supplementary game/play metadata) into distributed systems, ensuring sub-5-minute latency for real-time analysis
- **Manage dual-deployment architecture**: Local Python/pandas pipeline on PostgreSQL + Snowflake + GCP Cloud SQL, with automated failover and consistency validation
- **Scale feature computation** (separation metrics, reaction time detection, coverage quality scoring) from current 13,770 plays to multi-season, multi-sport datasets (~100M+ rows)
- **Implement data quality checks** and lineage tracking across all pipeline stages; maintain SLA compliance for 99.5% uptime on data warehouse refresh

### Machine Learning & Modeling (35%)
- **Develop and maintain the XGBoost completion prediction model** (current test AUC: 0.727) with hyperparameter optimization, regularization tuning, and monthly retraining on new weekly data
- **Design and execute SHAP-based interpretability analysis** to ensure models remain explainable to non-technical stakeholders; generate automated explanation reports for coaching staff
- **Build specialized models per play-context archetype** (e.g., 3-cluster play-situation models, defender-role-specific defensive models) using K-Means clustering and hierarchical analysis
- **Implement A/B testing frameworks** for model updates; track prediction lift vs. baselines in production
- **Create feature stores** with 75+ computed features (separation metrics, reaction times, coverage quality, temporal aggregates) for rapid model experimentation
- **Validate model drift** monthly; retrain with early stopping and regularization to maintain <0.02 train-test AUC gap

### Analytics & Insights (20%)
- **Own the analytical SQL query library** (6 advanced queries, 5+ basic queries) that powers weekly scouting reports; extend queries for new business questions from coaching staff
- **Drive insights from clustering analyses**: defender coverage archetypes (K=2, ~180 defenders), play-situation archetypes (K=2, 13,000+ plays), route effectiveness, situational analytics
- **Support Power BI dashboard team** with metric definitions, data refresh scheduling, and performance optimization for real-time dashboards consumed by scouts and coaches
- **Deliver weekly automated reports** (coverage quality rankings by defender, play-situation success rates, predictive alerts for anomalous plays)
- **Present findings** to analytics stakeholders, translating model outputs into strategic recommendations

### Cloud & DevOps (5%)
- **Manage cloud infrastructure** across GCP Cloud SQL and Snowflake; monitor compute costs and optimize query plans
- **Automate deployment pipelines** for model updates and ETL jobs; implement CI/CD for data quality validation
- **Version control** all notebooks, SQL, and Python modules; maintain reproducibility across team and seasons

---

## Required Qualifications

### Technical Skills
- **Python (production-grade)**: pandas, NumPy, scikit-learn, XGBoost; experience with large-scale data processing and optimization
- **SQL**: Advanced queries (window functions, CTEs, aggregations, optimization) on PostgreSQL/Snowflake; ability to write <1s queries on billion-row tables
- **Machine Learning**: Model training, hyperparameter tuning, regularization, cross-validation, SHAP/feature importance analysis; understanding of model overfitting and generalization
- **Data Pipelines**: Experience with Databricks, Delta Lake, or equivalent (Spark, Airflow); ETL orchestration and data quality validation
- **Cloud Platforms**: GCP (Cloud SQL, BigQuery) or AWS/Azure equivalent; Snowflake or equivalent cloud warehouse; cost optimization
- **Version Control**: Git, GitHub; branch management and CI/CD workflows

### Domain & Analytical Skills
- **Sports Analytics (preferred but not required)**: Familiarity with player tracking data, statistical frameworks for sports, or experience analyzing player performance metrics
- **Statistics**: Hypothesis testing, A/B test design, understanding of class imbalance and evaluation metrics for imbalanced classification
- **Visualization**: Ability to communicate technical results to non-technical stakeholders; experience with Tableau/Power BI or equivalent

### Soft Skills
- **Communication**: Translate complex ML models into business recommendations for coaches and front-office staff with varying technical backgrounds
- **Ownership**: Drive initiatives end-to-end (from data cleaning to stakeholder presentation); proactive problem-solving
- **Curiosity**: Comfort with ambiguous requirements; ability to define metrics and success criteria with stakeholders
- **Collaboration**: Work across analytics, coaching, and data engineering teams; contribute to code reviews and knowledge sharing

---

## Preferred Qualifications
- Experience with SHAP or other model interpretability frameworks
- Familiarity with K-Means clustering, hierarchical clustering, or other unsupervised learning techniques
- Prior work on sports analytics, player performance prediction, or similar real-time sports data systems
- Exposure to Databricks Medallion Architecture or similar multi-layer data modeling patterns
- Experience deploying models to production and monitoring for drift
- Knowledge of NFL rules, player positions, or football analytics (not required, but a plus)

---

## What You'll Own

### Day 1–30
- Understand the full architecture: data ingestion → feature engineering → modeling → dashboards
- Reproduce the current XGBoost model and SHAP analysis; validate train-test AUC and prediction stability
- Set up local development environment (PostgreSQL, Databricks, Snowflake connections)
- Own one weekly data refresh cycle end-to-end

### Month 1–3
- Ship one new model or significant feature improvement (e.g., position-specific defender models, or real-time play anomaly detection)
- Extend the feature store with 5+ new features driven by coach feedback
- Lead quarterly review of model performance with stakeholders

### Quarter 2+
- Scale pipeline to multi-season data (2020–2024); optimize for 10B+ row fact tables
- Build automated drift monitoring and retraining orchestration
- Develop next-generation models (e.g., defensive pressure prediction, route success probability by matchup)
- Mentor junior analysts on SHAP interpretation and model validation

---

## Technical Stack

| Component | Technology |
|-----------|-----------|
| Data Ingestion | Python (pandas), Databricks Notebooks |
| Data Lake | Delta Lake (Databricks), S3/GCS |
| Transformation | PySpark, SQL |
| Warehouse | Snowflake, PostgreSQL |
| Feature Store | CSV + metadata, future: Feast or Tecton |
| ML Models | XGBoost, scikit-learn, SHAP |
| Analytics | Advanced SQL, K-Means clustering, statistical tests |
| BI/Visualization | Power BI, Tableau |
| Orchestration | Databricks Jobs, Airflow (or similar) |
| Version Control | Git, GitHub |
| Infrastructure | GCP (Cloud SQL, BigQuery), AWS/Azure (optional) |

---

## Impact

- **Weekly scouting reports** are consumed by 50+ coaches and scouts; your models inform personnel decisions on 100+ players per season
- **Predictive accuracy** (72.7% AUC on play-level completion prediction) directly impacts draft strategy and game-planning
- **Coverage quality scoring** is used to evaluate defensive talent; rankings influence contract negotiations and trade decisions
- **Real-time insights** (e.g., anomalous plays, coverage mismatches) are delivered to sideline coaching staff during games
- **Defender archetypes** (tight-coverage corners vs. off-ball safeties) drive coaching staff alignment on coverage assignments

---

## Compensation & Benefits

- **Salary Range**: $150K–$220K (based on experience and location)
- **Equity**: Startup equity package (TBD based on role)
- **Remote Flexibility**: Hybrid (1–2 days/week in office for collaboration)
- **Professional Development**: Budget for conferences, courses, or certifications
- **Health & Wellness**: Comprehensive health insurance, 401(k) matching, gym stipend

---

## Location

- **Primary**: New York, NY or San Francisco, CA (relocation assistance available)
- **Remote**: Partial work-from-home permitted; regular team sync-ups required

---

## How to Apply

Submit your resume, a brief cover letter describing your experience with data pipelines and ML in production, and a portfolio link (GitHub, blog, or Kaggle profile) showcasing your work.

**Contact**: hiring@nflanalytics.com

---

## About Us

We are a forward-thinking sports analytics organization leveraging advanced data science to transform how NFL teams evaluate talent and strategy. Our mission is to democratize access to world-class data infrastructure and predictive models, enabling data-driven decision-making across the league. Our team combines deep domain expertise in football with software engineering rigor, building systems trusted by head coaches, GMs, and scouts.

---

## FAQ

**Q: Do I need to be a football expert?**  
A: No. Domain knowledge is a bonus, but the role is fundamentally about data engineering and ML. We'll teach you football.

**Q: What if I haven't used Databricks/Snowflake before?**  
A: Databricks is an extension of Spark; Snowflake is cloud SQL. If you're strong in SQL and Python, you'll pick these up quickly. We'll provide onboarding.

**Q: Is this role customer-facing?**  
A: Yes, but primarily through analytics reports and dashboards, not sales. You'll present to coaches and analytics staff; communication skills are valued.

**Q: What's the on-call expectation?**  
A: Minimal for a data role. Weekly data refreshes are automated; occasional debugging of pipeline failures or urgent model retraining may require <2hr turnaround.

**Q: What happens after the 2023 season data runs out?**  
A: We're adding 2024 and historical (2020–2022) data; the role scales indefinitely. Longer-term: we're building real-time tracking systems and expanding to other sports.
