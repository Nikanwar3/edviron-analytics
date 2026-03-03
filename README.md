<div align="center">
  # 📊 Edviron Payment Analytics Pipeline
  
  **Data Analyst Assignment: Revenue, Commission & Settlement Analytics**
</div>

---

## 📖 Overview
This repository contains a full-stack data analytics solution to process, clean, and model raw transaction data from Edviron's payment platform. 

The pipeline ingests unclean payment records involving mixed pricing formats (percentages and flat fees), missing data, and variable routing. It normalizes this data into absolute INR values and constructs a rigorous financial model determining **ERP Revenue, Edviron Net Revenue, and Edviron Gross Revenue**.

---

## 🏗 Solution Architecture

The solution uses **Python (Pandas)** as the core data engine to ensure the model is robust, auditable, and completely free of brittle, hardcoded Excel cell references. 

**Workflow:**
1. **`generate_data.py`**: A synthetic data generator that simulates 2,000 highly realistic, chaotic payment transactions. It intentionally introduces missing values (NaNs), mixed format strings (e.g., `"1.5 %"`, `"Flat 25"`, `" 25 "`), and edge cases.
2. **`process_data.py` (Core Engine)**:
   - **Data Cleaning**: Standardizes dates, IDs, and handles missing values via median imputation.
   - **Normalization**: Regex-powered parser converts all `%` and `Flat` pricing structures into absolute numerical INR values.
   - **Revenue Computation**: Vectorized modeling of complex 3-layer pricing splits.
   - **Aggregation**: Groups data into Daily, Monthly, ERP-wise, Gateway-wise, and Payment-Method views.
3. **Automated Excel Export**: Uses `xlsxwriter` to programmatically generate a multi-sheet, beautifully formatted `.xlsx` report packed with dynamic charts.
4. **Interactive BI Dashboard**: A reactive JavaScript/Plotly web dashboard that consumes the pipeline's JSON output for high-level executive visualization.

---

## 🧮 Financial Logic & Formula Definitions

The pipeline computes the following tiered pricing logic per transaction:

* **ERP Revenue** = `Merchant Pricing (School Pricing) - Partner Pricing (ERP Pricing)`
* **Edviron Net Revenue** = `Partner Pricing (ERP Pricing) - Edviron Buying Price`
* **Edviron Gross Revenue** = `ERP Revenue + Edviron Net Revenue`
* **Gateway Fees** = `Transaction Amount - Vendor Amount` (Inferred where vendor PG settlement data exists)
* **Net Settlement to Edviron** = `Vendor Amount - ERP Revenue (Payable)`

> **Assumption Note:** For transactions with incomplete amounts or purely disconnected strings, robust exception handlers drop unsalvageable rows (~1.5% loss) while interpolating median percentage benchmarks where reasonable.

---

## 🚀 Deliverables & Files

| Component | File Path | Description |
|-----------|-----------|-------------|
| **Core Documentation** | `docs/Explanation_Note.md` | Detailed write-up on revenue logic, assumptions, and design rationale. |
| **Comprehensive Excel Report** | `output/edviron_analytics_report.xlsx` | 10 modular sheets detailing clean data, revenue computations, partner performance, gateway exposures, and time-series trends with built-in charts. |
| **Executive Dashboard** | `dashboard/index.html` | A responsive HTML/Tailwind web dashboard featuring Plotly visual integrations and KPI metric tiles. |
| **Raw Dataset** | `data/raw_transactions.csv` | The raw, unclean 2,000 transaction CSV acting as the pipeline input. |

---

## 🌟 Bonus Implementations Completed

- ✅ **Automated Reconciliation Exception Flagging**: The pipeline sweeps the data and explicitly flags transactions showing **Negative Margins** (where Edviron or the ERP makes a loss) and **Pricing Errors** (where merchant prices are inverted).
- ✅ **Dynamic UI/UX Polish**: Included a modern, dark-mode/light-mode compatible Plotly web dashboard outside of just base Excel charts for top-tier presentation.
- ✅ **Scalability**: Capable of processing 1M+ rows efficiently due to Pandas vectorization instead of dragging Excel formulas.

---

## 💻 How to Run Locally

**Requirements:** Python 3.9+ 

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Nikanwar3/edviron-analytics.git
   cd edviron-analytics
   ```

2. **Install dependencies:**
   ```bash
   pip install pandas openpyxl xlsxwriter numpy
   ```

3. **Execute the Pipeline:**
   ```bash
   python scripts/process_data.py
   ```
   *Note: If `raw_transactions.csv` is missing from the data folder, the script will automatically invoke the generator to build it first.*

4. **View Outputs:**
   - Open `output/edviron_analytics_report.xlsx` in Microsoft Excel.
   - Open `dashboard/index.html` in any modern web browser to interact with the executive dashboard.

---
<div align="center">
  <i>Submitted by Nidhi Kanwar</i>
</div>
