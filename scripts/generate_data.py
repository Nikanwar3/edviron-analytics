"""
Edviron Analytics — Generate Realistic Sample Transaction Data
Creates raw, unclean transactional data mimicking real payment processing records.
"""
import csv
import random
import string
from datetime import datetime, timedelta

random.seed(42)

# Configuration
NUM_TRANSACTIONS = 2000
START_DATE = datetime(2024, 7, 1)
END_DATE = datetime(2024, 12, 31)

# Realistic data pools
SCHOOLS = [
    "Delhi Public School", "Ryan International", "Vidya Mandir",
    "St. Xavier's High School", "DAV Public School", "Kendriya Vidyalaya",
    "Modern School", "Springdales School", "Amity International",
    "The Heritage School", "Lotus Valley", "GD Goenka Public School",
    "Bal Bharati Public School", "Sanskriti School", "Pathways School",
    "The Shri Ram School", "Vasant Valley School", "Step by Step School",
    "Bluebells School", "Tagore International"
]

ERP_PARTNERS = [
    "EduConnect", "SchoolPad", "CampusEdge", "ERP360", "AcadFlow",
    "LearnTrack", "ClassMaster", "EduWare", "SmartCampus", "SchoolVerse"
]

GATEWAYS = ["Razorpay", "Paytm", "CCAvenue", "PayU", "Cashfree", "Easebuzz"]

PAYMENT_METHODS = [
    "UPI", "UPI", "UPI", "UPI",  # UPI is most common
    "Credit Card", "Credit Card",
    "Debit Card", "Debit Card", "Debit Card",
    "Net Banking",
    "Wallet",
    "EMI"
]

BANKS = [
    "HDFC Bank", "SBI", "ICICI Bank", "Axis Bank", "Kotak Mahindra",
    "Punjab National Bank", "Bank of Baroda", "Yes Bank", "IndusInd Bank",
    "Canara Bank", "Union Bank", "IDBI Bank", "", None  # some missing
]

STATUSES = [
    "SUCCESS", "SUCCESS", "SUCCESS", "SUCCESS", "SUCCESS",
    "SUCCESS", "SUCCESS", "SUCCESS",  # 80% success
    "FAILED", "FAILED",               # 10% failed
    "PENDING", "PENDING"              # 10% pending
]

CAPTURE_STATUSES = ["CAPTURED", "CAPTURED", "CAPTURED", "CAPTURED",
                    "NOT_CAPTURED", "PENDING", "", None]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Reyansh",
    "Sai", "Arnav", "Dhruv", "Kabir", "Ananya", "Diya", "Myra",
    "Sara", "Aadhya", "Isha", "Kiara", "Riya", "Prisha", "Anvi",
    "Rohan", "Ishaan", "Karthik", "Pranav", "Tanvi", "Sneha",
    "Nikhil", "Pooja", "Rahul", "Meera", "Amit", "Priya"
]

LAST_NAMES = [
    "Sharma", "Kumar", "Singh", "Gupta", "Verma", "Jain", "Agarwal",
    "Patel", "Reddy", "Chauhan", "Malhotra", "Kapoor", "Khanna",
    "Mehta", "Bhatia", "Rao", "Mishra", "Pandey", "Trivedi", "Shah"
]


def random_date():
    delta = END_DATE - START_DATE
    random_days = random.randint(0, delta.days)
    return START_DATE + timedelta(days=random_days)


def gen_order_id():
    prefix = random.choice(["ORD", "TXN", "PAY", "EDV"])
    num = ''.join(random.choices(string.digits, k=8))
    return f"{prefix}-{num}"


def gen_pricing(txn_amount):
    """Generate pricing in mixed formats (flat or %) — intentionally messy."""
    formats = []

    # Edviron buying (lowest) — 0.3% to 1.2% or flat 5-50
    if random.random() < 0.6:
        rate = round(random.uniform(0.3, 1.2), 2)
        edviron_buy = f"{rate}%"
    else:
        flat = round(random.uniform(5, 50), 0)
        edviron_buy = f"{int(flat)}"  # sometimes no "flat" label

    # Partner pricing (middle) — 0.8% to 2.0% or flat 15-100
    if random.random() < 0.55:
        rate = round(random.uniform(0.8, 2.0), 2)
        partner = f"{rate} %"  # inconsistent spacing
    else:
        flat = round(random.uniform(15, 100), 0)
        partner = f"Flat {int(flat)}"

    # Merchant pricing (highest) — 1.2% to 3.0% or flat 25-200
    if random.random() < 0.5:
        rate = round(random.uniform(1.2, 3.0), 2)
        merchant = f"{rate}%"
    else:
        flat = round(random.uniform(25, 200), 0)
        merchant = str(int(flat))

    return edviron_buy, partner, merchant


def gen_erp_commission(txn_amount):
    """Sometimes present, sometimes missing, sometimes wrong format."""
    r = random.random()
    if r < 0.3:
        return ""  # missing
    elif r < 0.5:
        return str(round(txn_amount * random.uniform(0.005, 0.02), 2))
    elif r < 0.7:
        return f"{round(random.uniform(0.5, 1.5), 2)}%"
    else:
        return str(round(random.uniform(10, 80), 0))


def generate_data():
    rows = []

    # Create a pool of students (some will repeat for frequency analysis)
    student_pool = []
    for _ in range(400):
        fname = random.choice(FIRST_NAMES)
        lname = random.choice(LAST_NAMES)
        student_pool.append(f"{fname} {lname}")

    for i in range(NUM_TRANSACTIONS):
        date = random_date()
        order_id = gen_order_id()

        # Transaction amounts: school fees typically 5000-150000
        txn_amount = round(random.choice([
            random.uniform(2000, 10000),
            random.uniform(10000, 50000),
            random.uniform(50000, 150000),
            random.uniform(500, 2000),
        ]), 2)

        # Intentionally messy: some amounts have extra spaces, some as strings
        if random.random() < 0.05:
            txn_amount_str = f" {txn_amount} "
        elif random.random() < 0.03:
            txn_amount_str = f"INR {txn_amount}"
        else:
            txn_amount_str = str(txn_amount)

        payment_method = random.choice(PAYMENT_METHODS)
        bank = random.choice(BANKS)
        gateway = random.choice(GATEWAYS)
        student = random.choice(student_pool)
        school = random.choice(SCHOOLS)
        erp = random.choice(ERP_PARTNERS)
        status = random.choice(STATUSES)
        capture = random.choice(CAPTURE_STATUSES)

        # Vendor amount (what gateway settles) — should be close to txn_amount minus gateway fee
        if status == "SUCCESS":
            vendor_amount = round(txn_amount * random.uniform(0.97, 0.995), 2)
        elif status == "PENDING":
            vendor_amount = ""
        else:
            vendor_amount = 0

        edviron_buy, partner_price, merchant_price = gen_pricing(txn_amount)
        erp_commission = gen_erp_commission(txn_amount)

        # Add some dirty data
        if random.random() < 0.02:
            student = ""  # missing student name
        if random.random() < 0.02:
            order_id = ""  # missing order ID
        if random.random() < 0.015:
            txn_amount_str = ""  # missing amount
        if random.random() < 0.01:
            date = None  # missing date

        row = {
            "Order ID": order_id,
            "Transaction Date": date.strftime("%Y-%m-%d") if date else "",
            "Transaction Amount": txn_amount_str,
            "Payment Method": payment_method,
            "Bank": bank if bank else "",
            "Gateway": gateway,
            "Student Name": student,
            "School Name": school,
            "ERP Partner": erp,
            "Vendor Amount": vendor_amount,
            "Partner Pricing (ERP)": partner_price,
            "Merchant Pricing (School)": merchant_price,
            "Edviron Buying Price": edviron_buy,
            "Status": status,
            "Capture Status": capture if capture else "",
            "ERP Commission": erp_commission
        }
        rows.append(row)

    return rows


def save_csv(rows, filepath):
    if not rows:
        return
    fieldnames = rows[0].keys()
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Generated {len(rows)} transactions -> {filepath}")


if __name__ == "__main__":
    import os
    data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
    os.makedirs(data_dir, exist_ok=True)
    rows = generate_data()
    save_csv(rows, os.path.join(data_dir, "raw_transactions.csv"))
