"""
Edviron Analytics — Data Cleaning, Revenue Computation & Excel Export
Complete pipeline: raw CSV → cleaned data → revenue calculations → Excel report
"""
import pandas as pd
import numpy as np
import re
import os
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ============================================================
# PART 1: DATA CLEANING & NORMALIZATION
# ============================================================

def parse_pricing(value, txn_amount):
    """
    Convert pricing value to absolute INR amount.
    Handles: '1.5%', '1.5 %', 'Flat 25', '25', empty, NaN
    """
    if pd.isna(value) or str(value).strip() == '':
        return np.nan

    val_str = str(value).strip()

    # Percentage format: "1.5%", "1.5 %", "1.5  %"
    pct_match = re.match(r'^([\d.]+)\s*%$', val_str)
    if pct_match:
        rate = float(pct_match.group(1))
        return round(txn_amount * rate / 100, 2)

    # Flat format: "Flat 25", "FLAT 25", "flat 25.0"
    flat_match = re.match(r'^[Ff][Ll][Aa][Tt]\s+([\d.]+)$', val_str)
    if flat_match:
        return round(float(flat_match.group(1)), 2)

    # Pure number (flat value)
    try:
        return round(float(val_str), 2)
    except ValueError:
        return np.nan


def parse_amount(value):
    """Clean transaction amount: remove 'INR', spaces, etc."""
    if pd.isna(value) or str(value).strip() == '':
        return np.nan
    val_str = str(value).strip()
    val_str = re.sub(r'[Ii][Nn][Rr]\s*', '', val_str).strip()
    try:
        return round(float(val_str), 2)
    except ValueError:
        return np.nan


def clean_data(df):
    """
    Part 1: Clean and normalize the raw dataset.
    - Handle missing values
    - Standardize pricing formats
    - Ensure numeric consistency
    """
    print(f"Raw data: {len(df)} rows, {len(df.columns)} columns")
    print(f"Missing values before cleaning:\n{df.isnull().sum()}\n")

    # 1. Clean Transaction Amount
    df['Transaction Amount'] = df['Transaction Amount'].apply(parse_amount)

    # 2. Drop rows with no transaction amount (can't compute anything)
    invalid_mask = df['Transaction Amount'].isna()
    print(f"Dropping {invalid_mask.sum()} rows with missing transaction amount")
    df = df[~invalid_mask].copy()

    # 3. Clean Vendor Amount
    df['Vendor Amount'] = pd.to_numeric(df['Vendor Amount'], errors='coerce')

    # 4. Parse Transaction Date
    df['Transaction Date'] = pd.to_datetime(df['Transaction Date'], errors='coerce')

    # 5. Fill missing dates with median date
    if df['Transaction Date'].isna().any():
        median_date = df['Transaction Date'].dropna().median()
        df['Transaction Date'].fillna(median_date, inplace=True)

    # 6. Fill missing Order IDs
    missing_ids = df['Order ID'].isna() | (df['Order ID'].str.strip() == '')
    for idx in df[missing_ids].index:
        df.loc[idx, 'Order ID'] = f"GEN-{idx:08d}"

    # 7. Fill missing Student Names
    df['Student Name'] = df['Student Name'].fillna('Unknown Student')
    df.loc[df['Student Name'].str.strip() == '', 'Student Name'] = 'Unknown Student'

    # 8. Fill missing Bank
    df['Bank'] = df['Bank'].fillna('Unknown')
    df.loc[df['Bank'].str.strip() == '', 'Bank'] = 'Unknown'

    # 9. Standardize Status
    df['Status'] = df['Status'].str.upper().str.strip()
    df['Status'] = df['Status'].fillna('UNKNOWN')

    # 10. Standardize Capture Status
    df['Capture Status'] = df['Capture Status'].fillna('UNKNOWN')
    df.loc[df['Capture Status'].str.strip() == '', 'Capture Status'] = 'UNKNOWN'

    # 11. Convert pricing to absolute INR values
    df['Edviron_Buy_INR'] = df.apply(
        lambda r: parse_pricing(r['Edviron Buying Price'], r['Transaction Amount']), axis=1
    )
    df['Partner_Price_INR'] = df.apply(
        lambda r: parse_pricing(r['Partner Pricing (ERP)'], r['Transaction Amount']), axis=1
    )
    df['Merchant_Price_INR'] = df.apply(
        lambda r: parse_pricing(r['Merchant Pricing (School)'], r['Transaction Amount']), axis=1
    )

    # 12. Fill missing computed prices with median percentages of txn amount
    for col in ['Edviron_Buy_INR', 'Partner_Price_INR', 'Merchant_Price_INR']:
        if df[col].isna().any():
            median_pct = (df[col].dropna() / df.loc[df[col].notna(), 'Transaction Amount']).median()
            df.loc[df[col].isna(), col] = df.loc[df[col].isna(), 'Transaction Amount'] * median_pct

    # 13. Add helper columns
    df['Year'] = df['Transaction Date'].dt.year
    df['Month'] = df['Transaction Date'].dt.month
    df['Month_Name'] = df['Transaction Date'].dt.strftime('%b %Y')
    df['Week'] = df['Transaction Date'].dt.isocalendar().week.astype('Int64')
    df['Day'] = df['Transaction Date'].dt.date
    df['Day_of_Week'] = df['Transaction Date'].dt.day_name()

    # 14. Detect pricing type for audit trail
    df['Edviron_Buy_Type'] = df['Edviron Buying Price'].apply(
        lambda x: 'Percentage' if '%' in str(x) else ('Flat' if str(x).strip() else 'Missing')
    )
    df['Partner_Price_Type'] = df['Partner Pricing (ERP)'].apply(
        lambda x: 'Percentage' if '%' in str(x) else ('Flat' if str(x).strip() else 'Missing')
    )
    df['Merchant_Price_Type'] = df['Merchant Pricing (School)'].apply(
        lambda x: 'Percentage' if '%' in str(x) else ('Flat' if str(x).strip() else 'Missing')
    )

    print(f"\nCleaned data: {len(df)} rows")
    print(f"Missing values after cleaning:\n{df[['Transaction Amount', 'Edviron_Buy_INR', 'Partner_Price_INR', 'Merchant_Price_INR']].isnull().sum()}")

    return df


# ============================================================
# PART 2: REVENUE & COMMISSION COMPUTATION
# ============================================================

def compute_revenues(df):
    """
    Compute all revenue metrics per transaction.
    
    Revenue Definitions:
    - ERP Revenue = Merchant Pricing - Partner Pricing
    - Edviron Net Revenue = Partner Pricing - Edviron Buying
    - Edviron Gross Revenue = ERP Revenue + Edviron Net Revenue
    - Gateway Fee = Transaction Amount - Vendor Amount (if available)
    - Net Settlement = Vendor Amount - ERP Revenue (payable to ERP)
    """
    # Core revenue calculations (only for SUCCESS transactions)
    success_mask = df['Status'] == 'SUCCESS'

    df['ERP_Revenue'] = df['Merchant_Price_INR'] - df['Partner_Price_INR']
    df['Edviron_Net_Revenue'] = df['Partner_Price_INR'] - df['Edviron_Buy_INR']
    df['Edviron_Gross_Revenue'] = df['ERP_Revenue'] + df['Edviron_Net_Revenue']

    # Gateway fees (inferred from transaction amount vs vendor amount)
    df['Gateway_Fee'] = np.where(
        df['Vendor Amount'].notna() & (df['Vendor Amount'] > 0),
        df['Transaction Amount'] - df['Vendor Amount'],
        np.nan
    )

    # Settlement amounts
    df['Amount_Payable_to_ERP'] = np.where(success_mask, df['ERP_Revenue'], 0)
    df['Amount_Retained_by_Edviron'] = np.where(success_mask, df['Edviron_Net_Revenue'], 0)

    # Net settlement (what Edviron actually keeps after paying ERP)
    df['Net_Settlement'] = np.where(
        success_mask & df['Vendor Amount'].notna(),
        df['Vendor Amount'] - df['Amount_Payable_to_ERP'],
        np.nan
    )

    # Take rates (as percentage of transaction amount)
    df['ERP_Take_Rate'] = (df['ERP_Revenue'] / df['Transaction Amount'] * 100).round(4)
    df['Edviron_Take_Rate'] = (df['Edviron_Net_Revenue'] / df['Transaction Amount'] * 100).round(4)
    df['Gross_Take_Rate'] = (df['Edviron_Gross_Revenue'] / df['Transaction Amount'] * 100).round(4)

    # Flag anomalies
    df['Negative_Margin'] = (df['Edviron_Net_Revenue'] < 0) | (df['ERP_Revenue'] < 0)
    df['Pricing_Error'] = (df['Merchant_Price_INR'] < df['Partner_Price_INR']) | \
                          (df['Partner_Price_INR'] < df['Edviron_Buy_INR'])

    # Parse ERP Commission field
    df['ERP_Commission_INR'] = df.apply(
        lambda r: parse_pricing(r['ERP Commission'], r['Transaction Amount']), axis=1
    )

    # Set non-success revenue to 0 for aggregation
    for col in ['ERP_Revenue', 'Edviron_Net_Revenue', 'Edviron_Gross_Revenue',
                'Amount_Payable_to_ERP', 'Amount_Retained_by_Edviron']:
        df[f'{col}_Effective'] = np.where(success_mask, df[col], 0)

    neg_margins = df['Negative_Margin'].sum()
    pricing_errors = df['Pricing_Error'].sum()
    print(f"\nRevenue computation complete.")
    print(f"  Negative margins flagged: {neg_margins}")
    print(f"  Pricing errors flagged: {pricing_errors}")

    return df


# ============================================================
# PART 3: REPORTS GENERATION
# ============================================================

def generate_reports(df):
    """Generate all required report DataFrames."""
    success = df[df['Status'] == 'SUCCESS']

    # 1. Daily Summary
    daily = success.groupby('Day').agg(
        Total_Transactions=('Order ID', 'count'),
        Total_GMV=('Transaction Amount', 'sum'),
        ERP_Revenue=('ERP_Revenue', 'sum'),
        Edviron_Net_Revenue=('Edviron_Net_Revenue', 'sum'),
        Edviron_Gross_Revenue=('Edviron_Gross_Revenue', 'sum'),
        Unique_Students=('Student Name', 'nunique'),
        Avg_Transaction=('Transaction Amount', 'mean')
    ).round(2).reset_index()
    daily.columns = ['Date', 'Transactions', 'GMV', 'ERP Revenue',
                     'Edviron Net Revenue', 'Edviron Gross Revenue',
                     'Unique Students', 'Avg Transaction']

    # 2. Monthly Summary
    monthly = success.groupby('Month_Name').agg(
        Total_Transactions=('Order ID', 'count'),
        Total_GMV=('Transaction Amount', 'sum'),
        ERP_Revenue=('ERP_Revenue', 'sum'),
        Edviron_Net_Revenue=('Edviron_Net_Revenue', 'sum'),
        Edviron_Gross_Revenue=('Edviron_Gross_Revenue', 'sum'),
        Unique_Students=('Student Name', 'nunique')
    ).round(2).reset_index()
    monthly.columns = ['Month', 'Transactions', 'GMV', 'ERP Revenue',
                       'Edviron Net Revenue', 'Edviron Gross Revenue', 'Unique Students']

    # 3. ERP Partner Performance
    erp_perf = success.groupby('ERP Partner').agg(
        Transactions=('Order ID', 'count'),
        GMV=('Transaction Amount', 'sum'),
        ERP_Revenue=('ERP_Revenue', 'sum'),
        Edviron_Revenue=('Edviron_Net_Revenue', 'sum'),
        Avg_Take_Rate=('Gross_Take_Rate', 'mean'),
        Schools=('School Name', 'nunique')
    ).round(2).reset_index()
    erp_perf.columns = ['ERP Partner', 'Transactions', 'GMV', 'ERP Revenue',
                        'Edviron Revenue', 'Avg Take Rate (%)', 'Schools']
    erp_perf = erp_perf.sort_values('GMV', ascending=False)

    # 4. Gateway Analysis
    gateway = df.groupby('Gateway').agg(
        Total_Transactions=('Order ID', 'count'),
        GMV=('Transaction Amount', 'sum'),
        Success=('Status', lambda x: (x == 'SUCCESS').sum()),
        Failed=('Status', lambda x: (x == 'FAILED').sum()),
        Pending=('Status', lambda x: (x == 'PENDING').sum()),
    ).reset_index()
    gateway['Success Rate (%)'] = (gateway['Success'] / gateway['Total_Transactions'] * 100).round(1)
    gateway['Failure Rate (%)'] = (gateway['Failed'] / gateway['Total_Transactions'] * 100).round(1)

    # Add revenue for successful only
    gw_rev = success.groupby('Gateway').agg(
        Edviron_Revenue=('Edviron_Net_Revenue', 'sum'),
        ERP_Revenue=('ERP_Revenue', 'sum')
    ).round(2).reset_index()
    gateway = gateway.merge(gw_rev, on='Gateway', how='left')
    gateway = gateway.sort_values('GMV', ascending=False)

    # 5. Payment Method Analysis
    payment = df.groupby('Payment Method').agg(
        Total_Transactions=('Order ID', 'count'),
        GMV=('Transaction Amount', 'sum'),
        Success=('Status', lambda x: (x == 'SUCCESS').sum()),
        Failed=('Status', lambda x: (x == 'FAILED').sum()),
    ).reset_index()
    payment['Success Rate (%)'] = (payment['Success'] / payment['Total_Transactions'] * 100).round(1)
    payment['Share (%)'] = (payment['Total_Transactions'] / len(df) * 100).round(1)
    payment = payment.sort_values('GMV', ascending=False)

    # 6. Pending vs Settled Exposure
    exposure = {
        'Capture Pending': len(df[df['Capture Status'] == 'PENDING']),
        'Capture Pending GMV': df[df['Capture Status'] == 'PENDING']['Transaction Amount'].sum(),
        'NOT Captured': len(df[df['Capture Status'] == 'NOT_CAPTURED']),
        'NOT Captured GMV': df[df['Capture Status'] == 'NOT_CAPTURED']['Transaction Amount'].sum(),
        'ERP Payable Outstanding': success['Amount_Payable_to_ERP'].sum(),
        'Edviron Retained': success['Amount_Retained_by_Edviron'].sum(),
        'Failed Transactions GMV': df[df['Status'] == 'FAILED']['Transaction Amount'].sum(),
        'Pending Transactions GMV': df[df['Status'] == 'PENDING']['Transaction Amount'].sum(),
    }
    exposure_df = pd.DataFrame([exposure]).T.reset_index()
    exposure_df.columns = ['Metric', 'Value']
    exposure_df['Value'] = exposure_df['Value'].round(2)

    # 7. Student Payment Frequency
    student_freq = df[df['Status'] == 'SUCCESS'].groupby('Student Name').agg(
        Payment_Count=('Order ID', 'count'),
        Total_Paid=('Transaction Amount', 'sum'),
        Schools=('School Name', 'nunique'),
        First_Payment=('Transaction Date', 'min'),
        Last_Payment=('Transaction Date', 'max')
    ).round(2).reset_index()
    student_freq = student_freq.sort_values('Payment_Count', ascending=False).head(50)

    # 8. Exception Flagging
    exceptions = df[df['Negative_Margin'] | df['Pricing_Error']].copy()
    exceptions = exceptions[['Order ID', 'Transaction Amount', 'ERP Partner', 'Gateway',
                             'Edviron_Buy_INR', 'Partner_Price_INR', 'Merchant_Price_INR',
                             'ERP_Revenue', 'Edviron_Net_Revenue', 'Negative_Margin', 'Pricing_Error']]

    return {
        'daily': daily,
        'monthly': monthly,
        'erp_performance': erp_perf,
        'gateway': gateway,
        'payment_method': payment,
        'exposure': exposure_df,
        'student_frequency': student_freq,
        'exceptions': exceptions
    }


# ============================================================
# EXPORT TO EXCEL WITH FORMATTING
# ============================================================

def export_excel(df, reports, filepath):
    """Export everything to a multi-sheet Excel workbook with formatting."""
    with pd.ExcelWriter(filepath, engine='xlsxwriter') as writer:
        workbook = writer.book

        # Formats
        header_fmt = workbook.add_format({
            'bold': True, 'bg_color': '#1B1464', 'font_color': 'white',
            'border': 1, 'text_wrap': True, 'valign': 'vcenter', 'font_size': 11
        })
        currency_fmt = workbook.add_format({'num_format': '₹#,##0.00', 'font_size': 10})
        pct_fmt = workbook.add_format({'num_format': '0.00%', 'font_size': 10})
        num_fmt = workbook.add_format({'num_format': '#,##0', 'font_size': 10})
        date_fmt = workbook.add_format({'num_format': 'yyyy-mm-dd', 'font_size': 10})
        red_fmt = workbook.add_format({'bg_color': '#FFE0E0', 'font_size': 10})
        green_fmt = workbook.add_format({'bg_color': '#E0FFE0', 'font_size': 10})
        title_fmt = workbook.add_format({
            'bold': True, 'font_size': 16, 'font_color': '#1B1464',
            'bottom': 2, 'bottom_color': '#1B1464'
        })
        subtitle_fmt = workbook.add_format({
            'bold': True, 'font_size': 12, 'font_color': '#666666'
        })

        # ---- Sheet 1: Cleaned Data ----
        df_export = df.copy()
        # Convert date columns for Excel compatibility
        for col in df_export.select_dtypes(include=['datetime64']).columns:
            df_export[col] = df_export[col].dt.strftime('%Y-%m-%d')
        if 'Day' in df_export.columns:
            df_export['Day'] = df_export['Day'].astype(str)

        df_export.to_excel(writer, sheet_name='Cleaned Data', index=False, startrow=2)
        ws = writer.sheets['Cleaned Data']
        ws.write(0, 0, 'Edviron Analytics — Cleaned Transaction Data', title_fmt)
        ws.write(1, 0, f'Total Records: {len(df_export)} | Generated: {datetime.now().strftime("%Y-%m-%d %H:%M")}', subtitle_fmt)
        for col_num, col_name in enumerate(df_export.columns):
            ws.write(2, col_num, col_name, header_fmt)
        ws.set_column('A:A', 16)  # Order ID
        ws.set_column('B:B', 12)  # Date
        ws.set_column('C:C', 15)  # Amount
        ws.autofilter(2, 0, len(df_export) + 2, len(df_export.columns) - 1)
        ws.freeze_panes(3, 0)

        # ---- Sheet 2: Revenue Computation ----
        rev_cols = ['Order ID', 'Transaction Date', 'Transaction Amount', 'Status',
                    'ERP Partner', 'Gateway', 'Payment Method',
                    'Edviron_Buy_INR', 'Partner_Price_INR', 'Merchant_Price_INR',
                    'ERP_Revenue', 'Edviron_Net_Revenue', 'Edviron_Gross_Revenue',
                    'Gateway_Fee', 'Amount_Payable_to_ERP', 'Amount_Retained_by_Edviron',
                    'ERP_Take_Rate', 'Edviron_Take_Rate', 'Negative_Margin', 'Pricing_Error']
        rev_df = df_export[rev_cols].copy()
        rev_df.to_excel(writer, sheet_name='Revenue Computation', index=False, startrow=2)
        ws2 = writer.sheets['Revenue Computation']
        ws2.write(0, 0, 'Revenue & Commission Computation', title_fmt)
        ws2.write(1, 0, 'Per-transaction revenue breakdown with anomaly flags', subtitle_fmt)
        for col_num, col_name in enumerate(rev_cols):
            ws2.write(2, col_num, col_name, header_fmt)
        ws2.autofilter(2, 0, len(rev_df) + 2, len(rev_cols) - 1)
        ws2.freeze_panes(3, 0)
        ws2.set_column('A:A', 16)
        ws2.set_column('C:C', 15)
        ws2.set_column('H:P', 14)

        # ---- Sheet 3: Daily Summary ----
        reports['daily'].to_excel(writer, sheet_name='Daily Summary', index=False, startrow=2)
        ws3 = writer.sheets['Daily Summary']
        ws3.write(0, 0, 'Daily Revenue Summary', title_fmt)
        ws3.write(1, 0, 'Aggregated by transaction date (SUCCESS only)', subtitle_fmt)
        for col_num, col_name in enumerate(reports['daily'].columns):
            ws3.write(2, col_num, col_name, header_fmt)

        # Add daily chart
        chart_daily = workbook.add_chart({'type': 'line'})
        nrows = len(reports['daily'])
        chart_daily.add_series({
            'name': 'Edviron Net Revenue',
            'categories': ['Daily Summary', 3, 0, nrows + 2, 0],
            'values': ['Daily Summary', 3, 4, nrows + 2, 4],
            'line': {'color': '#1B1464', 'width': 2}
        })
        chart_daily.add_series({
            'name': 'ERP Revenue',
            'categories': ['Daily Summary', 3, 0, nrows + 2, 0],
            'values': ['Daily Summary', 3, 3, nrows + 2, 3],
            'line': {'color': '#6C5CE7', 'width': 2}
        })
        chart_daily.set_title({'name': 'Daily Revenue Trend'})
        chart_daily.set_x_axis({'name': 'Date', 'num_font': {'rotation': -45}})
        chart_daily.set_y_axis({'name': 'Revenue (INR)'})
        chart_daily.set_size({'width': 900, 'height': 400})
        ws3.insert_chart('A' + str(nrows + 5), chart_daily)

        # ---- Sheet 4: Monthly Summary ----
        reports['monthly'].to_excel(writer, sheet_name='Monthly Summary', index=False, startrow=2)
        ws4 = writer.sheets['Monthly Summary']
        ws4.write(0, 0, 'Monthly Revenue Summary', title_fmt)
        for col_num, col_name in enumerate(reports['monthly'].columns):
            ws4.write(2, col_num, col_name, header_fmt)

        # Monthly chart
        chart_monthly = workbook.add_chart({'type': 'column'})
        nm = len(reports['monthly'])
        chart_monthly.add_series({
            'name': 'Edviron Net Revenue',
            'categories': ['Monthly Summary', 3, 0, nm + 2, 0],
            'values': ['Monthly Summary', 3, 4, nm + 2, 4],
            'fill': {'color': '#1B1464'}
        })
        chart_monthly.add_series({
            'name': 'ERP Revenue',
            'categories': ['Monthly Summary', 3, 0, nm + 2, 0],
            'values': ['Monthly Summary', 3, 3, nm + 2, 3],
            'fill': {'color': '#6C5CE7'}
        })
        chart_monthly.set_title({'name': 'Monthly Revenue Breakdown'})
        chart_monthly.set_size({'width': 700, 'height': 400})
        ws4.insert_chart('A' + str(nm + 5), chart_monthly)

        # ---- Sheet 5: ERP Performance ----
        reports['erp_performance'].to_excel(writer, sheet_name='ERP Performance', index=False, startrow=2)
        ws5 = writer.sheets['ERP Performance']
        ws5.write(0, 0, 'ERP Partner Performance', title_fmt)
        for col_num, col_name in enumerate(reports['erp_performance'].columns):
            ws5.write(2, col_num, col_name, header_fmt)

        # ERP chart
        chart_erp = workbook.add_chart({'type': 'bar'})
        ne = len(reports['erp_performance'])
        chart_erp.add_series({
            'name': 'Edviron Revenue',
            'categories': ['ERP Performance', 3, 0, ne + 2, 0],
            'values': ['ERP Performance', 3, 4, ne + 2, 4],
            'fill': {'color': '#1B1464'}
        })
        chart_erp.add_series({
            'name': 'ERP Revenue',
            'categories': ['ERP Performance', 3, 0, ne + 2, 0],
            'values': ['ERP Performance', 3, 3, ne + 2, 3],
            'fill': {'color': '#6C5CE7'}
        })
        chart_erp.set_title({'name': 'Revenue Split by ERP Partner'})
        chart_erp.set_size({'width': 700, 'height': 400})
        ws5.insert_chart('A' + str(ne + 5), chart_erp)

        # ---- Sheet 6: Gateway Analysis ----
        reports['gateway'].to_excel(writer, sheet_name='Gateway Analysis', index=False, startrow=2)
        ws6 = writer.sheets['Gateway Analysis']
        ws6.write(0, 0, 'Gateway-wise Analysis', title_fmt)
        for col_num, col_name in enumerate(reports['gateway'].columns):
            ws6.write(2, col_num, col_name, header_fmt)

        # ---- Sheet 7: Payment Method ----
        reports['payment_method'].to_excel(writer, sheet_name='Payment Method', index=False, startrow=2)
        ws7 = writer.sheets['Payment Method']
        ws7.write(0, 0, 'Payment Method Analysis', title_fmt)
        for col_num, col_name in enumerate(reports['payment_method'].columns):
            ws7.write(2, col_num, col_name, header_fmt)

        # Payment method pie chart
        chart_pm = workbook.add_chart({'type': 'pie'})
        np_m = len(reports['payment_method'])
        chart_pm.add_series({
            'name': 'Payment Method Mix',
            'categories': ['Payment Method', 3, 0, np_m + 2, 0],
            'values': ['Payment Method', 3, 1, np_m + 2, 1],
        })
        chart_pm.set_title({'name': 'Payment Method Distribution'})
        chart_pm.set_size({'width': 500, 'height': 400})
        ws7.insert_chart('A' + str(np_m + 5), chart_pm)

        # ---- Sheet 8: Exposure Report ----
        reports['exposure'].to_excel(writer, sheet_name='Exposure Report', index=False, startrow=2)
        ws8 = writer.sheets['Exposure Report']
        ws8.write(0, 0, 'Pending vs Settled Exposure Report', title_fmt)
        for col_num, col_name in enumerate(reports['exposure'].columns):
            ws8.write(2, col_num, col_name, header_fmt)
        ws8.set_column('A:A', 30)
        ws8.set_column('B:B', 18)

        # ---- Sheet 9: Student Frequency ----
        reports['student_frequency'].to_excel(writer, sheet_name='Student Frequency', index=False, startrow=2)
        ws9 = writer.sheets['Student Frequency']
        ws9.write(0, 0, 'Student Payment Frequency (Top 50)', title_fmt)
        for col_num, col_name in enumerate(reports['student_frequency'].columns):
            ws9.write(2, col_num, col_name, header_fmt)

        # ---- Sheet 10: Exceptions ----
        reports['exceptions'].to_excel(writer, sheet_name='Exceptions', index=False, startrow=2)
        ws10 = writer.sheets['Exceptions']
        ws10.write(0, 0, 'Exception Flagging — Negative Margins & Pricing Errors', title_fmt)
        ws10.write(1, 0, f'Total exceptions: {len(reports["exceptions"])}', subtitle_fmt)
        for col_num, col_name in enumerate(reports['exceptions'].columns):
            ws10.write(2, col_num, col_name, header_fmt)

    print(f"\nExcel report saved: {filepath}")
    return filepath


# ============================================================
# EXPORT JSON DATA FOR DASHBOARD
# ============================================================

def export_dashboard_data(df, reports, filepath):
    """Export aggregated data as JSON for the web dashboard."""
    import json

    success = df[df['Status'] == 'SUCCESS']

    dashboard = {
        "summary": {
            "total_transactions": int(len(df)),
            "success_transactions": int(len(success)),
            "total_gmv": round(float(df['Transaction Amount'].sum()), 2),
            "success_gmv": round(float(success['Transaction Amount'].sum()), 2),
            "erp_revenue": round(float(success['ERP_Revenue'].sum()), 2),
            "edviron_net_revenue": round(float(success['Edviron_Net_Revenue'].sum()), 2),
            "edviron_gross_revenue": round(float(success['Edviron_Gross_Revenue'].sum()), 2),
            "pending_exposure": round(float(df[df['Status'] == 'PENDING']['Transaction Amount'].sum()), 2),
            "unique_students": int(df['Student Name'].nunique()),
            "failed_count": int((df['Status'] == 'FAILED').sum()),
            "pending_count": int((df['Status'] == 'PENDING').sum()),
            "success_rate": round(float(len(success) / len(df) * 100), 1),
            "avg_transaction": round(float(success['Transaction Amount'].mean()), 2),
            "exceptions_count": int(df['Negative_Margin'].sum() + df['Pricing_Error'].sum()),
            "erp_payable_outstanding": round(float(success['Amount_Payable_to_ERP'].sum()), 2),
            "edviron_retained": round(float(success['Amount_Retained_by_Edviron'].sum()), 2),
        },
        "daily": [],
        "monthly": [],
        "erp_partners": [],
        "gateways": [],
        "payment_methods": [],
        "student_frequency": [],
        "status_breakdown": {
            "SUCCESS": int((df['Status'] == 'SUCCESS').sum()),
            "FAILED": int((df['Status'] == 'FAILED').sum()),
            "PENDING": int((df['Status'] == 'PENDING').sum()),
        }
    }

    # Daily data
    daily_grp = success.groupby(success['Transaction Date'].dt.strftime('%Y-%m-%d')).agg(
        txns=('Order ID', 'count'),
        gmv=('Transaction Amount', 'sum'),
        erp_rev=('ERP_Revenue', 'sum'),
        edv_rev=('Edviron_Net_Revenue', 'sum'),
        gross_rev=('Edviron_Gross_Revenue', 'sum'),
        students=('Student Name', 'nunique')
    ).reset_index()
    for _, row in daily_grp.iterrows():
        dashboard['daily'].append({
            'date': row['Transaction Date'],
            'transactions': int(row['txns']),
            'gmv': round(float(row['gmv']), 2),
            'erp_revenue': round(float(row['erp_rev']), 2),
            'edviron_revenue': round(float(row['edv_rev']), 2),
            'gross_revenue': round(float(row['gross_rev']), 2),
            'students': int(row['students'])
        })

    # Monthly data
    monthly_grp = success.groupby(success['Transaction Date'].dt.strftime('%Y-%m')).agg(
        txns=('Order ID', 'count'),
        gmv=('Transaction Amount', 'sum'),
        erp_rev=('ERP_Revenue', 'sum'),
        edv_rev=('Edviron_Net_Revenue', 'sum'),
        gross_rev=('Edviron_Gross_Revenue', 'sum'),
        students=('Student Name', 'nunique')
    ).reset_index()
    for _, row in monthly_grp.iterrows():
        dashboard['monthly'].append({
            'month': row['Transaction Date'],
            'transactions': int(row['txns']),
            'gmv': round(float(row['gmv']), 2),
            'erp_revenue': round(float(row['erp_rev']), 2),
            'edviron_revenue': round(float(row['edv_rev']), 2),
            'gross_revenue': round(float(row['gross_rev']), 2),
            'students': int(row['students'])
        })

    # ERP Partners
    erp_grp = success.groupby('ERP Partner').agg(
        txns=('Order ID', 'count'),
        gmv=('Transaction Amount', 'sum'),
        erp_rev=('ERP_Revenue', 'sum'),
        edv_rev=('Edviron_Net_Revenue', 'sum'),
        take_rate=('Gross_Take_Rate', 'mean'),
        schools=('School Name', 'nunique')
    ).reset_index()
    for _, row in erp_grp.iterrows():
        dashboard['erp_partners'].append({
            'name': row['ERP Partner'],
            'transactions': int(row['txns']),
            'gmv': round(float(row['gmv']), 2),
            'erp_revenue': round(float(row['erp_rev']), 2),
            'edviron_revenue': round(float(row['edv_rev']), 2),
            'take_rate': round(float(row['take_rate']), 2),
            'schools': int(row['schools'])
        })

    # Gateways
    for _, row in reports['gateway'].iterrows():
        dashboard['gateways'].append({
            'name': row['Gateway'],
            'transactions': int(row['Total_Transactions']),
            'gmv': round(float(row['GMV']), 2),
            'success': int(row['Success']),
            'failed': int(row['Failed']),
            'pending': int(row['Pending']),
            'success_rate': float(row['Success Rate (%)']),
            'edviron_revenue': round(float(row.get('Edviron_Revenue', 0)), 2),
            'erp_revenue': round(float(row.get('ERP_Revenue', 0)), 2)
        })

    # Payment methods
    for _, row in reports['payment_method'].iterrows():
        dashboard['payment_methods'].append({
            'name': row['Payment Method'],
            'transactions': int(row['Total_Transactions']),
            'gmv': round(float(row['GMV']), 2),
            'success': int(row['Success']),
            'failed': int(row['Failed']),
            'success_rate': float(row['Success Rate (%)']),
            'share': float(row['Share (%)'])
        })

    # Student frequency distribution
    freq = df[df['Status'] == 'SUCCESS'].groupby('Student Name')['Order ID'].count()
    freq_dist = freq.value_counts().sort_index()
    for count, num_students in freq_dist.items():
        dashboard['student_frequency'].append({
            'payments': int(count),
            'students': int(num_students)
        })

    with open(filepath, 'w') as f:
        json.dump(dashboard, f, indent=2)
    print(f"Dashboard data saved: {filepath}")

    return dashboard


# ============================================================
# MAIN
# ============================================================

def main():
    # Load raw data
    raw_path = os.path.join(DATA_DIR, "raw_transactions.csv")
    if not os.path.exists(raw_path):
        print("Generating sample data first...")
        from generate_data import generate_data, save_csv
        rows = generate_data()
        save_csv(rows, raw_path)

    print("=" * 60)
    print("EDVIRON ANALYTICS PIPELINE")
    print("=" * 60)

    # Load
    df = pd.read_csv(raw_path)
    print(f"\nLoaded {len(df)} raw transactions\n")

    # Part 1: Clean
    print("-" * 40)
    print("PART 1: Data Cleaning & Normalization")
    print("-" * 40)
    df = clean_data(df)

    # Save cleaned data
    df.to_csv(os.path.join(OUTPUT_DIR, "cleaned_transactions.csv"), index=False)
    print(f"Cleaned data saved to output/cleaned_transactions.csv")

    # Part 2: Revenue Computation
    print("\n" + "-" * 40)
    print("PART 2: Revenue & Commission Computation")
    print("-" * 40)
    df = compute_revenues(df)

    # Part 3: Reports
    print("\n" + "-" * 40)
    print("PART 3: Report Generation")
    print("-" * 40)
    reports = generate_reports(df)
    for name, report_df in reports.items():
        print(f"  {name}: {len(report_df)} rows")

    # Export Excel
    print("\n" + "-" * 40)
    print("EXPORT: Excel Workbook")
    print("-" * 40)
    excel_path = os.path.join(OUTPUT_DIR, "edviron_analytics_report.xlsx")
    export_excel(df, reports, excel_path)

    # Export dashboard JSON
    print("\n" + "-" * 40)
    print("EXPORT: Dashboard Data (JSON)")
    print("-" * 40)
    json_path = os.path.join(OUTPUT_DIR, "dashboard_data.json")
    export_dashboard_data(df, reports, json_path)

    # Print summary
    success = df[df['Status'] == 'SUCCESS']
    print("\n" + "=" * 60)
    print("PIPELINE COMPLETE")
    print("=" * 60)
    print(f"  Total Transactions:     {len(df):,}")
    print(f"  Successful:             {len(success):,}")
    print(f"  Total GMV:              ₹{df['Transaction Amount'].sum():,.2f}")
    print(f"  ERP Revenue:            ₹{success['ERP_Revenue'].sum():,.2f}")
    print(f"  Edviron Net Revenue:    ₹{success['Edviron_Net_Revenue'].sum():,.2f}")
    print(f"  Edviron Gross Revenue:  ₹{success['Edviron_Gross_Revenue'].sum():,.2f}")
    print(f"  Pending Exposure:       ₹{df[df['Status'] == 'PENDING']['Transaction Amount'].sum():,.2f}")
    print(f"  Exceptions Flagged:     {df['Negative_Margin'].sum() + df['Pricing_Error'].sum()}")
    print(f"\n  Excel Report: {excel_path}")
    print(f"  Dashboard JSON: {json_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()
