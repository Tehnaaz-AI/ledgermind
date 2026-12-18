"""Load synthetic resolved cases for non-live-demo vendors into Hindsight."""

from typing import Any

from memory import RETAIN_WAIT_SECONDS, close_memory_client, retain_resolution


def _case(
    vendor_id: str,
    vendor_name: str,
    invoice_number: str,
    po_number: str,
    issue_type: str,
    detail: str,
    action: str,
    reason: str,
) -> tuple[dict[str, Any], dict[str, str], str, str]:
    invoice = {
        "vendor_id": vendor_id,
        "vendor_name": vendor_name,
        "invoice_number": invoice_number,
        "po_number": po_number,
    }
    return invoice, {"type": issue_type, "detail": detail}, action, reason


SEED_CASES = [
    (*_case("V004", "Deccan Office Supplies", "INV-DS-291", "PO-4119", "price_variance",
            "Unit price was 3.0% above the purchase order.", "approved",
            "Annual rate-card renewal was confirmed by procurement."), "Procurement"),
    (*_case("V004", "Deccan Office Supplies", "INV-DS-296", "PO-7441", "quantity_mismatch",
            "Invoice quantity exceeded the PO by 2 units.", "rejected",
            "No approved change order was available."), "AP reviewer"),
    (*_case("V005", "Godavari Packaging", "INV-GP-188", "PO-5203", "price_variance",
            "Unit price was 2.5% above the purchase order.", "approved",
            "A signed seasonal pricing addendum was on file."), "Procurement"),
    (*_case("V005", "Godavari Packaging", "INV-GP-193", "PO-8560", "quantity_mismatch",
            "Invoice quantity was 10 rolls below the PO.", "request clarification",
            "Warehouse receipt count was needed before payment."), "AP reviewer"),
    (*_case("V006", "Charminar IT Services", "INV-CI-081", "PO-6388", "price_variance",
            "Monthly service price was 4.0% above the purchase order.", "approved",
            "The revised support tier was approved in the renewal."), "IT procurement"),
    (*_case("V006", "Charminar IT Services", "INV-CI-084", "PO-6388", "quantity_mismatch",
            "Invoice included one extra service month.", "rejected",
            "The contract term did not include the additional month."), "AP reviewer"),
    (*_case("V003", "Kaveri Logistics", "INV-8798", "PO-3402", "duplicate",
            "Invoice number had already been processed.", "rejected",
            "The original invoice was paid; duplicate payment was blocked."), "AP reviewer"),
    (*_case("V003", "Kaveri Logistics", "INV-8802", "PO-3402", "duplicate",
            "Invoice number had already been processed.", "rejected",
            "A matching invoice had already cleared payment."), "AP reviewer"),
]


def main() -> None:
    try:
        for index, (invoice, issue, action, reason, approver) in enumerate(SEED_CASES, start=1):
            record = retain_resolution(invoice, issue, action, reason, approver)
            print(f"Retained {index}/{len(SEED_CASES)}: {record}")
        print(f"Seed complete. Configured post-retain wait: {RETAIN_WAIT_SECONDS:g}s.")
    finally:
        close_memory_client()


if __name__ == "__main__":
    main()
