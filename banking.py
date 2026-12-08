"""Shared conversation rules for the browser and WhatsApp demo."""

import csv
import re
from pathlib import Path

with Path(__file__).with_name("accounts.csv").open(encoding="utf-8", newline="") as data:
    ACCOUNTS = {row["id"]: row for row in csv.DictReader(data)}

MENUS = {
    "menu": ("Get Balance", "Get Mini Statement", "Debit Card Services",
             "Interest Certificate", "More Services"),
    "more-services": ("Account Services", "Cheque Services", "Loan Services",
                      "Deposits & NRI", "Banking Forms", "Digital Banking",
                      "Complaints & Feedback", "Locate Branch/ATM",
                      "Language", "Holiday Calendar"),
    "account-services": ("View Account Details", "Account Statement", "Pension Slip",
                         "KYC Update", "Email Update", "Nominee Services",
                         "View Beneficiary", "Wealth Services", "Form 15G/H"),
    "account-statement": ("Deposit Statement", "Loan Statement"),
    "nominee-services": ("View Nominee", "Update Nominee"),
    "wealth-services": ("Relationship Manager", "View Investments"),
    "form-15g-h": ("Form Status", "Submit Form 15G/H"),
    "debit-card-services": ("Apply for Debit Card", "Track Debit Card",
                            "Reissue Debit Card", "Debit Card Info", "Block Debit Card"),
    "interest-certificate": ("Deposit Certificate", "Education Loan Annual",
                             "Education Loan Interest", "Home Loan Annual",
                             "Home Loan Interest", "TDS Certificate"),
    "cheque-services": ("Request Cheque Book", "Track Cheque Book", "Stop Cheque Book"),
    "loan-services": ("Home Loan", "Car Loan", "Gold Loan", "Personal Loan",
                      "Education Loan", "Preapproved Loans", "Agriculture Loans"),
    "deposits-nri": ("Savings Account", "Term Deposit", "Recurring Deposit", "NRE/NRO Accounts"),
    "banking-forms": ("Aadhaar Linking", "PPF/Loan Linking", "Public Provident Fund",
                      "NPS Opening Form", "Nomination Form", "Senior Citizen Scheme"),
    "digital-banking": ("YONO Lite", "YONO Business", "YONO", "Net Banking",
                        "Open Instant Account", "FASTag Services"),
    "complaints-feedback": ("Raise Complaint", "Track Complaint", "Submit Feedback",
                            "Deactivate YONO/UPI", "Help & Contacts", "Deregister"),
    "locate-branch-atm": ("Find Branch", "Find ATM"),
    "language": ("English", "Hindi", "Marathi", "Tamil", "Gujarati", "Telugu", "Bengali", "Punjabi"),
}

INFO = {
    "debit-card-info": "Debit card controls typically cover ATM, online and point-of-sale use.",
    "track-debit-card": "Sample card order CARD-DEMO-01 · Dispatched.",
    "track-cheque-book": "Sample cheque book order CHQ-DEMO-01 · In transit.",
    "view-nominee": "Sample nominee · Demo Nominee A.",
    "view-beneficiary": "Sample beneficiary · Demo Recipient A · Active.",
    "relationship-manager": "Sample relationship manager · Demo Advisor.",
    "view-investments": "Sample investment portfolio · ₹12,000.",
    "form-status": "Sample Form 15G/H status · Received.",
    "track-complaint": "Sample complaint CASE-DEMO-01 · Under review.",
    "help-contacts": "Type menu to return to the main menu. This classroom demo uses fictional accounts.",
    "find-branch": "Sample result · Demo Central Branch · Jalgaon (fictional listing).",
    "find-atm": "Sample result · Demo Central ATM · Jalgaon (fictional listing).",
    "holiday-calendar": "Sample holiday calendar · 26 January, 15 August and 2 October.",
    "home-loan": "A home loan can finance a home purchase or construction.",
    "car-loan": "A car loan can finance a vehicle purchase.",
    "gold-loan": "Gold jewellery can serve as collateral for a gold loan.",
    "personal-loan": "A personal loan is generally unsecured.",
    "education-loan": "An education loan can help finance tuition and related study costs.",
    "preapproved-loans": "Sample eligibility result · No preapproved offer for this profile.",
    "agriculture-loans": "Agriculture loans can support crop expenses and farm equipment.",
    "savings-account": "A savings account supports deposits and everyday withdrawals.",
    "term-deposit": "A term deposit holds a lump sum for a fixed period.",
    "recurring-deposit": "A recurring deposit builds savings through regular contributions.",
    "nre-nro-accounts": "NRE and NRO accounts are account types used by eligible non-resident Indians.",
    "yono-lite": "YONO Lite is a mobile banking channel.",
    "yono-business": "YONO Business is a digital banking channel for business customers.",
    "yono": "YONO is a mobile banking and services channel.",
    "net-banking": "Net banking provides account access through a browser.",
    "open-instant-account": "Demo preview · An instant account journey starts with eligibility and onboarding.",
    "fastag-services": "FASTag supports electronic toll payments using RFID.",
}

ACTIONS = {
    "apply-for-debit-card", "reissue-debit-card", "block-debit-card", "kyc-update",
    "email-update", "update-nominee", "submit-form-15g-h", "request-cheque-book",
    "stop-cheque-book", "raise-complaint", "submit-feedback", "deactivate-yono-upi", "deregister",
}
FORMS = {"aadhaar-linking", "ppf-loan-linking", "public-provident-fund",
         "nps-opening-form", "nomination-form", "senior-citizen-scheme"}

def slug(label):
    return re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")

LABELS = {slug(label): label for labels in MENUS.values() for label in labels}
LABELS["menu"] = "Main Menu"
PARENTS = {slug(label): menu for menu, labels in MENUS.items() for label in labels}
CERTIFICATES = {slug(label) for label in MENUS["interest-certificate"]}
REPORTS = {"get-mini-statement", "deposit-statement", "loan-statement", "pension-slip"} | CERTIFICATES
ACCOUNT_OPTIONS = tuple((key, row["name"]) for key, row in ACCOUNTS.items())
ALIASES = {"hi": "menu", "hello": "menu", "hey": "menu", "hi-sbi": "menu",
           "balance": "get-balance", "balance-enquiry": "get-balance",
           "mini-statement": "get-mini-statement", "more": "more-services",
           "debit-card": "debit-card-services", "help": "menu",
           "main-menu": "menu", "accounts": "switch-account"}
ACTIVITY = (
    ("07 Dec 2026", "Sample credit", 1200),
    ("04 Dec 2026", "Sample withdrawal", -350),
    ("02 Dec 2026", "Sample credit", 800),
    ("29 Nov 2026", "Sample payment", -125),
    ("26 Nov 2026", "Sample credit", 600),
)

def inr(value):
    digits = str(abs(value))
    tail = digits[-3:]
    prefix = digits[:-3]
    while prefix:
        tail = f"{prefix[-2:]},{tail}"
        prefix = prefix[:-2]
    return ("−" if value < 0 else "") + "₹" + tail + ".00"

def report_lines(service, account_id):
    row = ACCOUNTS[account_id]
    balance = int(row["balance"])
    lines = [f"Sample profile · {row['name']} ({account_id.upper()})"]
    if service in {"get-mini-statement", "deposit-statement", "loan-statement"}:
        lines.append("Closing balance · " + (inr(balance) if service != "loan-statement" else inr(0)))
        activity = ACTIVITY if service != "loan-statement" else (
            ("05 Dec 2026", "Sample repayment", -1500),
            ("05 Nov 2026", "Sample repayment", -1500),
        )
        lines.extend(f"{date} · {label} · {inr(amount)}" for date, label, amount in activity)
    elif service == "pension-slip":
        lines.extend(("Sample period · November 2026", "Sample net pension · ₹18,500.00"))
    else:
        lines.extend(("Sample financial year · 2025–26", "Illustrative amount · " + inr(0 if service == "tds-certificate" else 1250)))
    return lines

def conversation(message, previous=None):
    previous = previous or {}
    account = previous.get("account")
    if not isinstance(account, str) or account not in ACCOUNTS:
        account = None
    screen = previous.get("screen")
    if not isinstance(screen, str) or screen not in {*MENUS, "accounts", "confirm", "result"}:
        screen = "menu"
    pending = previous.get("pending")
    if not isinstance(pending, str) or pending not in LABELS:
        pending = None

    def reply(title, body, options, next_screen, report=None):
        return {
            "title": title, "body": body,
            "options": [{"id": key, "label": label, "number": i}
                        for i, (key, label) in enumerate(options, 1)],
            "state": {"account": account, "screen": next_screen, "pending": pending},
            "profile": ACCOUNTS[account]["name"] if account else None,
            **({"report": report} if report else {}),
        }

    def menu(key, intro=None):
        choices = [(slug(label), label) for label in MENUS[key]]
        if key != "menu":
            choices.append((PARENTS.get(key, "menu"), "Back"))
        body = ("Welcome to ABCDE Bank. Choose a service to explore with sample accounts."
                if key == "menu" else "Choose a service below.")
        return reply("Explore our services" if key == "menu" else LABELS[key],
                     intro or body, choices, key)

    def profiles():
        return reply("Choose a sample account", "Select a demo profile to continue.",
                     (*ACCOUNT_OPTIONS, ("menu", "Main Menu")), "accounts")

    def result(key, body, report=None):
        back = PARENTS.get(key, "menu")
        options = [(back, "Back" if back != "menu" else "Main Menu")]
        if back != "menu":
            options.append(("menu", "Main Menu"))
        return reply(LABELS.get(key, "Service result"), body, options, "result", report)

    command = slug(message)
    command = ALIASES.get(command, command)
    if command.isascii() and command.isdecimal() and len(command) <= 2:
        number = int(command)
        if screen in MENUS:
            choices = [slug(label) for label in MENUS[screen]]
            if screen != "menu":
                choices.append(PARENTS[screen])
        elif screen == "accounts":
            choices = [*ACCOUNTS, "menu"]
        elif screen == "confirm" and pending in ACTIONS:
            choices = ["confirm-action", PARENTS[pending]]
        else:
            back = PARENTS.get(pending, "menu")
            choices = [back, "menu"] if back != "menu" else ["menu"]
        if 1 <= number <= len(choices):
            command = choices[number - 1]

    if command == "menu":
        pending = None
        return menu("menu")
    if command == "switch-account":
        pending = None
        return profiles()
    if command in ACCOUNTS:
        account = command
        if screen == "accounts" and pending:
            command = pending
        else:
            pending = None
            return menu("menu", f"Sample profile selected · {ACCOUNTS[account]['name']}. Choose a service.")
    if command in MENUS:
        pending = None
        return menu(command)
    if command == "confirm-action" and account and screen == "confirm" and pending in ACTIONS:
        return result(pending, f"Simulation complete · {LABELS[pending]}.\nReference · {account.upper()}-SIM")
    if command in {"get-balance", "view-account-details"} | REPORTS | ACTIONS:
        pending = command
        if account is None:
            return profiles()
        row = ACCOUNTS[account]
        amount = inr(int(row["balance"]))
        if command == "get-balance":
            return result(command, f"Available balance\n{amount}\n\n{row['name']} · {account.upper()}")
        if command == "view-account-details":
            return result(command, f"{row['name']} · {account.upper()}\nSample Savings · Demo Central Branch\nAvailable balance · {amount}")
        if command in REPORTS:
            body = "\n".join(report_lines(command, account))
            return result(command, body, f"/reports/{account}/{command}.pdf")
        return reply(LABELS[command], f"Simulate this request for {row['name']} ({account.upper()})?",
                     (("confirm-action", "Confirm simulation"), (PARENTS[command], "Cancel")), "confirm")
    if command in INFO or command in FORMS or command in {slug(label) for label in MENUS["language"]}:
        pending = command
        if command in INFO:
            body = INFO[command]
        elif command in FORMS:
            body = f"Sample form preview · {LABELS[command]}. A bank would provide the official application form."
        elif command == "english":
            body = "This demo is in English."
        else:
            body = f"{LABELS[command]} is in the service catalogue. This demo runs in English."
        return result(command, body)
    if screen == "accounts":
        return profiles()
    if screen == "confirm" and pending in ACTIONS:
        return conversation(pending, previous)
    return menu(screen if screen in MENUS else "menu",
                "Choose a listed option or type menu. Use sample profiles for this demo.")

def report_pdf(service, account_id):
    def pdf_text(value):
        substitutions = {"₹": "INR ", "−": "-", "·": "|", "–": "-"}
        for char, replacement in substitutions.items():
            value = value.replace(char, replacement)
        return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content = "BT /F1 11 Tf 15 TL 51 785 Td\n"
    lines = ["ABCDE Bank / DEMO DOCUMENT", "", LABELS[service], "",
             *report_lines(service, account_id), "", "Fictional sample. For classroom demonstration only."]
    content += "\n".join(f"({pdf_text(line)}) Tj T*" for line in lines) + "\nET"
    stream = content.encode("latin-1", errors="replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream",
    ]
    document = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, item in enumerate(objects, 1):
        offsets.append(len(document))
        document.extend(f"{index} 0 obj\n".encode() + item + b"\nendobj\n")
    xref = len(document)
    document.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        document.extend(f"{offset:010} 00000 n \n".encode())
    document.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(document)
