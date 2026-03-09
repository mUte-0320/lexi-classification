"""
src/document_schemas.py

Predefined extraction schemas for various document types.
"""

from typing import Dict

# ---------------------------------------------------------------------------
# Predefined Schemas
# ---------------------------------------------------------------------------

DOCUMENT_SCHEMAS: Dict[str, Dict[str, str]] = {
    "Commercial Invoice": {
        "invoice_number": "Main invoice number or reference",
        "invoice_date": "Date the invoice was issued",
        "exporter_name": "Name of the sending company (the exporter, seller, or vendor)",
        "exporter_location": "Location or address from where the goods are being exported (origin/port of loading)",
        "buyer_name": "Name of the buyer (the entity purchasing the goods)",
        "consignee_name": "Name of the company receiving the goods (consignee, or notify party)",
        "country_of_origin": "Country where the goods were manufactured or produced",
        "port_of_loading": "Port or airport from which goods are shipped/exported (origin port)",
        "port_of_discharge": "Port or airport where goods arrive at the destination",
        "delivery_location": "Final destination city/address where the goods are delivered after arrival",
        "total_amount": "Total final financial amount due",
        "currency": "Currency of the total amount",
        "payment_terms": "Terms of payment (e.g. days from shipment)",
        "mode_of_shipment": "Mode of shipment (e.g. Air, Sea)",
        "line_items": "Array of individual items, detailing product description, quantity, and price",
    },
    "Purchase Order": {
        "po_number": "Purchase order number",
        "po_date": "Date the purchase order was created",
        "buyer_name": "Company issuing the purchase order",
        "supplier_name": "Company receiving the purchase order",
        "total_amount": "Total order value",
        "delivery_date": "Requested delivery date",
        "payment_terms": "Terms of payment",
        "line_items": "Array of products ordered",
    },
    "Receipt": {
        "merchant_name": "Name of the store or merchant",
        "receipt_date": "Date of the transaction",
        "total_amount": "Total amount paid",
        "tax_amount": "Tax amount (VAT/GST/Sales Tax)",
        "payment_method": "How it was paid (Cash, Visa, etc.)",
        "line_items": "Array of items purchased",
    },
    "Bank Statement": {
        "bank_name": "Name of the bank",
        "account_holder": "Name of the person or company owning the account",
        "account_number": "Bank account number",
        "statement_period": "Date range of the statement",
        "opening_balance": "Starting balance for the period",
        "closing_balance": "Ending balance for the period",
    },
    "Contract": {
        "document_title": "Title of the contract or agreement",
        "effective_date": "Date the contract goes into effect",
        "parties": "Names of the entities entering into the agreement",
        "governing_law": "Jurisdiction or governing law",
        "signatures_present": "Boolean or string indicating if it is signed",
    },
    "Generic": {
        "document_title": "Main title or heading of the document",
        "date": "Primary date mentioned",
        "key_entities": "Main people or companies involved",
        "summary": "1-2 sentence summary of what the document is",
    },
}

SUPPORTED_TYPES = list(DOCUMENT_SCHEMAS.keys())
