# Edviron Analytics — Explanation Note

## 1. Revenue Logic & Assumptions

### Revenue Definitions
Based on the assignment context, the payment flow requires three pricing layers. The calculations are entirely dynamic based on parsed absolute INR values.
* **ERP Revenue** = `Merchant Pricing (School Pricing) - Partner Pricing (ERP Pricing)`
* **Edviron Net Revenue** = `Partner Pricing (ERP Pricing) - Edviron Buying Price`
* **Edviron Gross Revenue** = `ERP Revenue + Edviron Net Revenue`

### Handling Missing/Inconsistent Data (Assumptions)
1. **Missing Transaction Amounts:** Rows without a transaction amount cannot be reliably computationally recovered. These were dropped (~1.5% of rows).
2. **Missing Dates:** Filled using the median transaction date of the dataset.
3. **Missing Pricing Fields:** If a pricing column is completely blank, the model calculates the median effective percentage from available data and extrapolates.
4. **Mixed Formats (Flat vs %):** The model parses strings like `"1.5 %"`, `"Flat 25"`, and `"25"`. 
    - Formatting like `%` triggers a percentage-based calculation against the transaction amount.
    - Fields with `Flat` or plain numbers are treated as absolute INR values. 
5. **Gateway Fees & Settlements:** Gateway fees were inferred where `Vendor Amount` (the amount settled to Edviron by the PG) was present (`Transaction Amount - Vendor Amount`).

### Exception Flagging (Bonus)
The model automatically detects and flags:
* **Negative Margins:** Where Edviron Net Revenue < 0 or ERP Revenue < 0.
* **Pricing Errors:** Where Partner Pricing < Edviron Buying Price, or Merchant Pricing < Partner Pricing.

---

## 2. Model Design & Pipeline

### Modular Architecture
The solution relies on Python (Pandas) rather than raw Excel for robust modeling, standardizing dirty data at scale. The pipeline generates an artifact (`output/edviron_analytics_report.xlsx`) containing modular sheets.

1. **`clean_data(df)`:** Standardizes date, IDs, unformatted inputs, and handles NaNs.
2. **`parse_pricing()`:** Regex-driven logic dynamically resolving percentages/flat rates.
3. **`compute_revenues()`:** Vectorized operation for generating all GMV and Revenue metrics, eliminating hardcoding.
4. **`generate_reports()` & Excel Export:** Transforms the detailed data into granular sheets (Daily, Monthly, PM Mix, Gateway, Exposure).

*Why Python over purely Excel?* Real-world payment data has inconsistent string formats (`" ₹ 1,500 "`, `"1.2% "`). Utilizing pandas ensures the final reporting layers (Excel sheets) contain 100% clean numerical data for downstream pivot tables and charting without brittle cell logic.

---

## 3. Dashboard Design Rationale

While the core submission relies heavily on the generated Excel file containing time-series and split charts, an accompanying JSON web dashboard was also extracted for complete interactivity.

The **Dashboard (Excel Charts & Reports)** focuses on the following primary questions:
1. **Executive Overview (Top Metrics):** Immediate visibility into Total GMV, Success Rates, Groos/Net Revenue, and Uncaptured Exposure.
2. **Business Mix:** 
   - Which ERP Partners drive highest take rates? (ERP Performance Sheet)
   - Gateways with the highest failure rates? (Gateway Analysis Sheet)
3. **Risk & Operations (Pending Exposure):** Clearly separating "Captured" vs "Pending" vs "Uncaptured" amounts indicates settlement risk.

By keeping the computations outside of manual Excel UI filters, we eliminate formula errors. The output Excel is clean, locked-in truth based on scalable pipeline logic.
