r"""
test_classify.py

Quick test script for the Lexi Classification API.
Usage:
    .venv\Scripts\python test_classify.py path/to/your.pdf
"""

import json
import sys
import requests

API_URL = "http://localhost:8000/api/v1/classify"

# --- Edit your schema here ---
SCHEMA = {
    "invoice_number": "Invoice number or reference",
    "invoice_date": "Date of the invoice",
    "total_amount": "Total amount due",
    "currency": "Currency used",
    "sender_name": "Name or company of the sender",
    "recipient_name": "Name or company of the recipient",
}

DOCUMENT_TYPE = "Invoice"  # optional hint


def test(pdf_path: str):
    print(f"\n[Sending] {pdf_path}\n")

    with open(pdf_path, "rb") as f:
        response = requests.post(
            API_URL,
            files={"pdf_file": (pdf_path, f, "application/pdf")},
        )

    if response.status_code != 200:
        print(f"[Error] {response.status_code}: {response.text}")
        return

    result = response.json()

    print(f"[Document] Type : {result['document_type']}")
    print(f"[Results] Conf. : {result['overall_confidence']:.0%}")
    print(f"[Time] Timestamp: {result['extraction_timestamp']}\n")

    print(f"{'Field':<25} {'Value':<40} {'Conf':>6}  {'Page':>5}")
    print("-" * 82)
    for name, data in result["fields"].items():
        value = str(data["value"]) if data["value"] is not None else "—"
        conf  = f"{data['confidence']:.0%}"
        page  = str(data["page"]) if data["page"] else "—"
        print(f"{name:<25} {value:<40} {conf:>6}  {page:>5}")

    if result["warnings"]:
        print("\n[Warnings]")
        for w in result["warnings"]:
            print(f"   * {w}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: .venv\\Scripts\\python test_classify.py path/to/your.pdf")
        sys.exit(1)
    test(sys.argv[1])
