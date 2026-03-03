# Edviron Data Analyst Assignment
**(Revenue, Commission & Settlement Analytics)**

A robust Python-based data pipeline built to ingest raw, unformatted payment transaction data, clean/normalize mixed formats (`%` vs `Flat`), execute complex internal revenue accounting across 3 layers (Edviron Buying, ERP Partner pricing, School Merchant pricing), and output a fully dynamic Excel model and Interactive Web Dashboard.

## Features & Deliverables

1. **Synthetic Data Generator (`generate_data.py`)**: Realistic data simulator generating 2,000 poorly formatted transaction logs (simulating real-world payment data issues like missing values and mixed percentage/flat fee structures).
2. **Data Model Pipeline (`process_data.py`)**: 
   - Normalizes pricing to absolute INR.
   - Computes logic for **ERP Revenue**, **Edviron Net Revenue**, and **Gateway Fees**.
   - Aggregates daily/monthly trends, ERP Partner performance, Payment Method analysis, and Gateway statistics.
3. **Automated Excel Report (`output/edviron_analytics_report.xlsx`)**: 10 distinct, thoroughly formatted sheets with built-in charts and exception flag summaries.
4. **Interactive Dashboard (`dashboard/index.html`)**: Beautiful, responsive KPI dashboard automatically fetching JSON data from the pipeline outputs.

---

## Folder Structure

```
edviron-analytics/
│
├── requirements.txt            # Python dependencies
├── README.md                   # This file
├── docs/
│   └── Explanation_Note.md     # PDF-equivalent doc detailing Revenue Logic & Assumptions
│
├── scripts/
│   ├── generate_data.py        # Generates messy dataset
│   └── process_data.py         # Data cleaning, computation, Excel exporting
│
├── data/                       # Contains raw generated CSV
├── output/                     # Contains generated Excel & dashboard JSON
│
└── dashboard/                  
    └── index.html              # Interactive visual dashboard
```

---

## How to Run the Pipeline locally

1. Navigate to the project folder.
2. Install the Pandas processing stack:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the complete pipeline (generates data, cleans it, calculates revenues, and builds the Excel file + JSON):
   ```bash
   python scripts/process_data.py
   ```
4. **View Outputs:**
   - Open `output/edviron_analytics_report.xlsx` in Excel.
   - Open `dashboard/index.html` in any web browser to view the interactive dashboard.

---

## Requirements fulfilled:
- [x] Handle missing values and normalize pricing (Flat vs. %).
- [x] Convert pricing fields to absolute INR values processing.
- [x] Compute ERP Revenue, Edviron Net Revenue, Gross Revenue, and Gateway Fees.
- [x] Maintain settlement arrays per Edviron vs ERP.
- [x] Produce Daily/Weekly/Monthly, Gateway, and Exposure aggregated reports via Pivot constructs/Pandas natively into Excel.
- [x] **Bonus**: Added flag tagging logic for `Negative_Margin` gaps and `Pricing_Error` inversions.
- [x] Include comprehensive Interactive Dashboard.
- [x] Explanation Note provided in `docs/Explanation_Note.md`.
