"""Three-way comparison between invoice lines and purchase orders."""

from typing import Any

from data import PURCHASE_ORDERS


def match(invoice: dict[str, Any], seen_numbers: set[str]) -> list[dict[str, str]]:
    """Return discrepancies found when comparing an invoice with its PO and history."""
    issues: list[dict[str, str]] = []
    invoice_number = str(invoice.get("invoice_number", ""))
    po_number = str(invoice.get("po_number", ""))

    if invoice_number in seen_numbers:
        issues.append(
            {
                "type": "duplicate",
                "detail": f"Invoice number {invoice_number} has already been processed.",
            }
        )

    po = PURCHASE_ORDERS.get(po_number)
    if po is None:
        issues.append(
            {
                "type": "missing_po",
                "detail": f"Purchase order {po_number} does not exist.",
            }
        )
        return issues

    invoice_items = invoice.get("items") or []
    po_items = po.get("items") or []
    if not invoice_items or not po_items:
        issues.append(
            {
                "type": "quantity_mismatch",
                "detail": "Invoice or purchase order has no comparable line items.",
            }
        )
        return issues

    invoice_item = invoice_items[0]
    po_item = po_items[0]
    expected_quantity = float(po_item["quantity"])
    actual_quantity = float(invoice_item["quantity"])
    if actual_quantity != expected_quantity:
        issues.append(
            {
                "type": "quantity_mismatch",
                "detail": (
                    f"{invoice_item.get('description', 'Line item')}: invoice quantity "
                    f"{actual_quantity:g} differs from PO quantity {expected_quantity:g}."
                ),
            }
        )

    expected_price = float(po_item["unit_price"])
    actual_price = float(invoice_item["unit_price"])
    if expected_price and actual_price != expected_price:
        difference = (actual_price - expected_price) / expected_price * 100
        issues.append(
            {
                "type": "price_variance",
                "detail": (
                    f"{invoice_item.get('description', 'Line item')}: invoice unit price "
                    f"₹{actual_price:,.2f} vs PO ₹{expected_price:,.2f} "
                    f"({difference:+.2f}% variance)."
                ),
            }
        )

    return issues


def invoice_total(invoice: dict[str, Any]) -> float:
    """Calculate the pre-tax invoice total from its line items."""
    return sum(
        float(item.get("quantity", 0)) * float(item.get("unit_price", 0))
        for item in invoice.get("items", [])
    )
