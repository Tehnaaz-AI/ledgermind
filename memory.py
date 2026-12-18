"""Hindsight-backed memory operations and an in-process activity feed."""

import logging
import os
import threading
import time
from datetime import datetime, timezone
from typing import Any

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
BANK_ID = os.getenv("BANK_ID", "ledgermind")
RETAIN_WAIT_SECONDS = max(0.0, float(os.getenv("RETAIN_WAIT_SECONDS", "3")))
_activity: list[dict[str, str]] = []
_activity_lock = threading.Lock()
_raw_response_logged = False
_raw_response_lock = threading.Lock()

try:
    from hindsight_client import Hindsight
except ImportError:
    Hindsight = None  # type: ignore[assignment,misc]

_client: Any | None = None
if Hindsight is not None and os.getenv("HINDSIGHT_URL") and os.getenv("HINDSIGHT_API_KEY"):
    _client = Hindsight(
        base_url=os.environ["HINDSIGHT_URL"],
        api_key=os.environ["HINDSIGHT_API_KEY"],
    )


def _log_activity(event_type: str, detail: str) -> None:
    event = {
        "type": event_type.upper(),
        "detail": detail,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    with _activity_lock:
        _activity.append(event)
        del _activity[:-20]


def get_memory_log() -> list[dict[str, str]]:
    with _activity_lock:
        return list(reversed(_activity))


def _record_text(invoice: dict[str, Any], issue: dict[str, str], action: str, reason: str, approver: str) -> str:
    reason_with_identity = (
        f"{reason} (Vendor {invoice['vendor_name']}, id {invoice['vendor_id']})"
    )
    detail = issue["detail"].rstrip(". ")
    return (
        f"Vendor {invoice['vendor_name']} (id {invoice['vendor_id']}), "
        f"invoice {invoice['invoice_number']}: {issue['type']} - {detail} "
        f"against {invoice['po_number']}. Resolution: {action}. Reason: {reason_with_identity}. "
        f"Approved by: {approver}."
    )


def _response_text(response: Any) -> list[str]:
    """Normalize common Hindsight response shapes into individual text entries."""
    if response is None:
        return []
    if isinstance(response, str):
        return [response.strip()] if response.strip() else []
    if isinstance(response, (list, tuple)):
        return [text for item in response for text in _response_text(item)]
    if isinstance(response, dict):
        if "results" in response:
            return _response_text(response["results"])
        if "text" in response:
            return _response_text(response["text"])
        return [str(response)]
    for attribute in ("results", "text"):
        value = getattr(response, attribute, None)
        if value is not None:
            return _response_text(value)
    return [str(response)]


def _log_raw_response_once(response: Any) -> None:
    global _raw_response_logged
    with _raw_response_lock:
        if not _raw_response_logged:
            logger.info("Raw Hindsight response: %r", response)
            _raw_response_logged = True


def retain_resolution(
    invoice: dict[str, Any],
    issue: dict[str, str],
    action: str,
    reason: str,
    approver: str,
) -> str:
    """Retain one concise resolution record; invoice contents are never stored."""
    if _client is None:
        raise RuntimeError("Hindsight is not configured; set HINDSIGHT_URL and HINDSIGHT_API_KEY.")
    content = _record_text(invoice, issue, action, reason, approver)
    _client.retain(bank_id=BANK_ID, content=content)
    _log_activity("RETAIN", f"{invoice['vendor_name']} (id {invoice['vendor_id']}): {issue['type']}")
    if RETAIN_WAIT_SECONDS:
        time.sleep(RETAIN_WAIT_SECONDS)
    return content


def recall_history(invoice: dict[str, Any], issue: dict[str, str]) -> list[str]:
    if _client is None:
        _log_activity("RECALL", f"{invoice['vendor_name']} (id {invoice['vendor_id']}): memory unavailable")
        return []
    query = (
        f"Vendor {invoice['vendor_name']} (id {invoice['vendor_id']}), "
        f"invoice {invoice['invoice_number']}: prior cases about {issue['type']} "
        f"({issue['detail']}) against {invoice['po_number']}."
    )
    response = _client.recall(bank_id=BANK_ID, query=query)
    _log_raw_response_once(response)
    vendor_id = str(invoice["vendor_id"])
    history = [text for text in _response_text(response) if vendor_id in text]
    _log_activity("RECALL", f"{invoice['vendor_name']} (id {vendor_id}): {len(history)} matching case(s)")
    return history


def vendor_profile(vendor_name: str, vendor_id: str) -> str:
    if _client is None:
        raise RuntimeError("Hindsight is not configured; set HINDSIGHT_URL and HINDSIGHT_API_KEY.")
    query = (
        f"What discrepancy patterns does {vendor_name} (id {vendor_id}) show, "
        "and which have we approved or rejected?"
    )
    response = _client.reflect(bank_id=BANK_ID, query=query)
    _log_raw_response_once(response)
    _log_activity("REFLECT", f"{vendor_name} (id {vendor_id})")
    return "\n".join(_response_text(response)) or str(response)


def memory_configured() -> bool:
    return _client is not None


def close_memory_client() -> None:
    if _client is not None:
        _client.close()
