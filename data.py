"""Synthetic Indian accounts-payable data for the LedgerMind demo."""

from copy import deepcopy
from typing import Any


PURCHASE_ORDERS: dict[str, dict[str, Any]] = {
    "PO-1187": {
        "vendor_id": "V001",
        "vendor_name": "Sharma Traders",
        "items": [
            {"description": "A4 copier paper, 75 GSM (ream)", "quantity": 500, "unit_price": 285.00},
        ],
    },
    "PO-2254": {
        "vendor_id": "V002",
        "vendor_name": "Sharma Trading Co",
        "items": [
            {"description": "Thermal receipt rolls, 80 mm", "quantity": 300, "unit_price": 42.50},
        ],
    },
    "PO-3402": {
        "vendor_id": "V003",
        "vendor_name": "Kaveri Logistics",
        "items": [
            {"description": "Regional freight, Hyderabad to Vijayawada", "quantity": 12, "unit_price": 8_500.00},
        ],
    },
    "PO-4119": {
        "vendor_id": "V004",
        "vendor_name": "Deccan Office Supplies",
        "items": [
            {"description": "Ergonomic office chair", "quantity": 24, "unit_price": 6_750.00},
        ],
    },
    "PO-5203": {
        "vendor_id": "V005",
        "vendor_name": "Godavari Packaging",
        "items": [
            {"description": "Corrugated shipping carton, 5-ply", "quantity": 2_000, "unit_price": 18.00},
        ],
    },
    "PO-6388": {
        "vendor_id": "V006",
        "vendor_name": "Charminar IT Services",
        "items": [
            {"description": "Managed endpoint support, monthly", "quantity": 10, "unit_price": 12_500.00},
        ],
    },
    "PO-7441": {
        "vendor_id": "V004",
        "vendor_name": "Deccan Office Supplies",
        "items": [
            {"description": "Laser printer toner cartridge", "quantity": 40, "unit_price": 1_850.00},
        ],
    },
    "PO-8560": {
        "vendor_id": "V005",
        "vendor_name": "Godavari Packaging",
        "items": [
            {"description": "Food-grade stretch wrap, 500 mm", "quantity": 150, "unit_price": 320.00},
        ],
    },
}


def _invoice(
    vendor_id: str,
    vendor_name: str,
    invoice_number: str,
    po_number: str,
    quantity: float,
    unit_price: float,
) -> dict[str, Any]:
    return {
        "vendor_id": vendor_id,
        "vendor_name": vendor_name,
        "invoice_number": invoice_number,
        "po_number": po_number,
        "items": [
            {
                "description": PURCHASE_ORDERS[po_number]["items"][0]["description"]
                if po_number in PURCHASE_ORDERS
                else "Consulting services",
                "quantity": quantity,
                "unit_price": unit_price,
            }
        ],
    }


DEMO_INVOICES: dict[str, dict[str, Any]] = {
    "sharma_1": _invoice("V001", "Sharma Traders", "INV-2041", "PO-1187", 500, 296.40),
    "sharma_2": _invoice("V001", "Sharma Traders", "INV-2077", "PO-1187", 500, 296.40),
    "sharma_trading_variance": _invoice(
        "V002", "Sharma Trading Co", "INV-5521", "PO-2254", 300, 44.20
    ),
    "kaveri_dup": _invoice("V003", "Kaveri Logistics", "INV-8810", "PO-3402", 12, 8_500.00),
    "clean_1": _invoice("V004", "Deccan Office Supplies", "INV-DS-310", "PO-4119", 24, 6_750.00),
    "missing_po": _invoice("V006", "Charminar IT Services", "INV-CI-090", "PO-9999", 10, 12_500.00),
    "qty_mismatch": _invoice("V005", "Godavari Packaging", "INV-GP-204", "PO-5203", 1_900, 18.00),
}

# This invoice was processed before the demo session began.
INITIAL_SEEN_NUMBERS = {"INV-8810"}


def get_demo_invoices() -> dict[str, dict[str, Any]]:
    """Return fresh copies so requests cannot mutate the demo fixtures."""
    return deepcopy(DEMO_INVOICES)
