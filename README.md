# StockSense Clinic Medicine Planner

**Team-Delta** · Internectual Project Team · Sprint 2026-11-23 to 2026-11-29

## Client: Vanamitra Rural Health Network

Vanamitra Rural Health Network is a charitable trust that runs 12 small rural clinics. Each clinic keeps a daily stock ledger for its essential medicines, and the trust's central store sends supplies every week. Clinics run out of basics like ORS and paracetamol during the monsoon while other medicines expire on the shelf, because indents are written from memory. Ledger entries are typed by different staff, so names, numbers and dates are inconsistent, and a typing mistake (1000 instead of 100) can trigger a wrong order. The trust's pharmacist wants StockSense: a clean ledger, a weekly demand forecast for every clinic and medicine, recommended indent quantities with urgency, a list of unusual entries to check, and a weekly review report with availability figures for the trust's coordinators.

**Sprint goal:** Turn the clinics' stock ledgers into weekly demand forecasts, recommended indents with urgency, a review list of unusual entries and a weekly availability report.

## Team and parts

- **Harini K**: Weekly Demand Forecast (AI & ML)

- **Manikanta Repaka**: Reorder & Safety Stock Engine (AI & ML)

- **Nandini M C**: Unusual Entry Detection (AI & ML)

- **Sirigiri Tagore**: Stock Ledger Cleaning & Weekly Consumption (Python)

- **Vignesh Aadepu**: Availability Insights & Weekly Review (Data Analytics, integration owner) (integration owner this week)

## Contract between the parts

## Repository structure

```
stocksense/
├── README.md
├── run_all.py                # integration owner: runs every part in order
├── shared/                   # files one part produces and other parts read
├── ledger/    (Tagore)       # stock ledger cleaning + weekly consumption
├── forecast/  (Harini)       # weekly demand forecast per clinic and medicine
├── reorder/   (Manikanta)    # days of cover, safety stock, indent quantities
├── anomaly/   (Nandini)      # unusual issue quantities for review
└── insights/  (Vignesh)      # availability KPIs, charts, weekly review report
```

Every part keeps its own sample copies of the shared files in `<part>/sample/` so nobody waits for a teammate. When the owner's shared file is merged, switch the path (keep it configurable).

## Medicines in scope (use exactly these codes and units)

| medicine_code | name | unit | pack_size |
|---|---|---|---|
| PCM500 | Paracetamol 500 mg | tablet | 100 |
| ORS | Oral rehydration salts | sachet | 50 |
| AMX250 | Amoxicillin 250 mg | capsule | 100 |
| MET500 | Metformin 500 mg | tablet | 100 |
| AML5 | Amlodipine 5 mg | tablet | 100 |
| IFA | Iron and folic acid | tablet | 100 |
| ZNC20 | Zinc 20 mg dispersible | tablet | 100 |
| CTZ10 | Cetirizine 10 mg | tablet | 100 |

Clinics: `VRH-01` to `VRH-12`. Dates ISO (YYYY-MM-DD). Weeks start on Monday. All quantities are in the unit above (tablets, capsules or sachets), never in packs, except `indent_packs`.

## Shared files (who owns what, and when it is ready)

| File | Produced by | Used by | Ready by | Columns |
|---|---|---|---|---|
| `shared/medicines.csv` | ledger (Tagore) | all parts | Day 2 | medicine_code, name, unit, pack_size, lead_time_days (7 for all, 14 for AMX250) |
| `shared/stock_daily_clean.csv` | ledger (Tagore) | anomaly, insights, reorder | Day 2 | date, clinic_id, medicine_code, received_qty, issued_qty, closing_qty |
| `shared/weekly_consumption.csv` | ledger (Tagore) | forecast, insights | Day 4 | week_start, clinic_id, medicine_code, issued_qty, stockout_days |
| `shared/forecast_next_4w.csv` | forecast (Harini) | reorder, insights | Day 4 | clinic_id, medicine_code, week_start, forecast_qty, method |
| `shared/indent_recommendations.csv` | reorder (Manikanta) | insights | Day 4 | clinic_id, medicine_code, closing_qty, avg_daily_forecast, days_of_cover, reorder_point, indent_qty, indent_packs, urgency (URGENT / SOON / OK) |
| `shared/anomalies.csv` | anomaly (Nandini) | insights | Day 4 | date, clinic_id, medicine_code, issued_qty, expected_qty, score, method, reason |

## Interfaces

- `ledger/clean_ledger.py`: `clean_ledger(raw: DataFrame, medicines: DataFrame) -> tuple[DataFrame, DataFrame]` (clean, rejected with `reason`); `ledger/weekly.py`: `weekly_consumption(clean: DataFrame) -> DataFrame`.
- `forecast/forecast.py`: `forecast_next_weeks(weekly: DataFrame, weeks=4) -> DataFrame`.
- `reorder/reorder.py`: `days_of_cover(stock, forecast) -> DataFrame`; `recommend(stock, forecast, medicines, service_level=0.95) -> DataFrame`.
- `anomaly/detect.py`: `robust_flags(daily: DataFrame, z=3.5) -> DataFrame`; `isolation_flags(daily: DataFrame) -> DataFrame`.
- `insights/kpis.py`: `availability(daily: DataFrame) -> DataFrame`; `insights/weekly_review.py` writes `insights/out/weekly_review_<week_start>.md`.

## Running the whole product

### Setup & Installation
Ensure Python 3.10+ is installed with the required dependencies:
```bash
pip install pandas matplotlib pytest
```

### One-Command Pipeline Run
Run the entire product end-to-end with a single command:
```bash
python run_all.py
```
This automatically runs each stage in order:
1. `ledger`: cleans daily records and computes weekly consumption.
2. `forecast` and `anomaly`: computes 4-week demand projections and flags suspicious entries.
3. `reorder`: calculates days of cover and indent quantities with urgency ratings.
4. `insights`: calculates availability KPIs, renders charts, and writes the coordinator weekly review report.

Output artifacts:
- Report: `insights/out/weekly_review_<week_start>.md`
- Charts: `insights/out/availability_heatmap.png`, `insights/out/stockout_by_clinic.png`

## Parts and Owners

| Part | Owner | Role | Key Responsibilities & Contract Outputs |
|---|---|---|---|
| `ledger/` | Sirigiri Tagore | Python Developer | Stock ledger cleaning & weekly aggregation (`shared/medicines.csv`, `shared/stock_daily_clean.csv`, `shared/weekly_consumption.csv`) |
| `forecast/` | Harini K | AI & ML Engineer | 4-week weekly demand forecast per clinic and medicine (`shared/forecast_next_4w.csv`) |
| `anomaly/` | Nandini M C | AI & ML Engineer | Unusual issue quantity detection for review (`shared/anomalies.csv`) |
| `reorder/` | Manikanta Repaka | AI & ML Engineer | Days of cover, safety stock, and indent quantities (`shared/indent_recommendations.csv`) |
| `insights/` | Vignesh Aadepu | Data Analytics (Integration Owner) | Availability KPIs, visual charts, and weekly coordinator review report (`insights/out/weekly_review_<week_start>.md`) |
| `run_all.py` | Vignesh Aadepu | Integration Owner | Master pipeline orchestrator connecting all stages |

## Report Artifacts & Visualizations

The generated weekly review report integrates data and visualizations directly for the Monday review meeting:
- **Weekly Review Report**: [insights/out/weekly_review_2026-11-02.md](insights/out/weekly_review_2026-11-02.md)
- **Availability Heatmap**: ![Availability Heatmap](insights/out/availability_heatmap.png)
- **Stockout Distribution**: ![Stockouts by Clinic](insights/out/stockout_by_clinic.png)

## Integration Notes (Contract Mismatches Fixed)

As integration owner this week, the following contract alignments and interface protections were implemented:
1. **Configurable Path Resolution**: Handled seamless fallback between `shared/` and local sample files (`<part>/sample/`). If a teammate's part is unmerged or missing, `run_all.py` and `weekly_review.py` automatically utilize the contract baseline to avoid blocking.
2. **Column Header Whitespace Normalization**: Added defensive `.str.strip()` sanitization to ensure leading/trailing whitespace in CSV headers does not break dictionary or DataFrame key lookups.
3. **Unit vs. Commercial Pack Alignment**: Enforced that all ledger entries, forecasts, and indent quantities remain strictly in base dosage units (`tablet`, `capsule`, `sachet`). Packaging conversions are strictly confined to `indent_packs` using ceiling division based on `pack_size` from `medicines.csv`.
4. **Dynamic Week-Start Resolution**: Standardized weekly reporting boundaries to ISO Monday dates (`YYYY-MM-DD`). The weekly review report generator dynamically infers the target review week from `weekly_consumption.csv` or `stock_daily_clean.csv`.
5. **Defensive Formatting & Empty State Protection**: Guaranteed that tables (e.g. URGENT/SOON indents, anomalies) render human-readable fallback messages (e.g., *"No unusual entries detected"*) instead of failing or producing malformed Markdown when zero rows match a filter.

## How we work

1. Create a branch named after your ticket key (for example `aiml-07-w5-02`). Never push directly to `main`.

2. Build your ticket in your part's folder. Commit often with clear messages.

3. Open a pull request into `main` and submit the PR link on your ticket in the Internectual workspace.

4. Review one teammate's pull request every week (comment and approve).

5. The integration owner merges approved pull requests, makes everything run together, updates this README with run steps and the live demo link.



_This repository is private during the sprint and becomes public afterwards so you can show it in your portfolio._