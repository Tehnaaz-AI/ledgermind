"""FastAPI application for the LedgerMind accounts-payable demo."""

import logging
import threading
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agent import decide
from data import DEMO_INVOICES, INITIAL_SEEN_NUMBERS, PURCHASE_ORDERS, get_demo_invoices
from matching import invoice_total, match
from memory import close_memory_client, get_memory_log, retain_resolution, vendor_profile

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="LedgerMind", description="Memory-powered accounts-payable exception agent.")
app.mount("/static", StaticFiles(directory="static"), name="static")
_seen_numbers = set(INITIAL_SEEN_NUMBERS)
_seen_lock = threading.Lock()


@app.on_event("shutdown")
def close_hindsight_client() -> None:
    close_memory_client()


class ResolveRequest(BaseModel):
    invoice: dict[str, Any]
    issue: dict[str, str]
    action: str = Field(min_length=1, max_length=80)
    reason: str = Field(min_length=1, max_length=1000)
    approver: str = Field(default="Demo reviewer", min_length=1, max_length=120)


@app.get("/")
def index() -> FileResponse:
    return FileResponse("static/index.html")


@app.get("/api/invoices")
def invoices() -> dict[str, dict[str, Any]]:
    scenarios = get_demo_invoices()
    for invoice in scenarios.values():
        invoice["total"] = round(invoice_total(invoice), 2)
    return scenarios


@app.post("/api/process/{key}")
def process_invoice(key: str) -> dict[str, Any]:
    invoice = DEMO_INVOICES.get(key)
    if invoice is None:
        raise HTTPException(status_code=404, detail=f"Unknown invoice scenario: {key}")
    invoice = {**invoice, "items": [dict(item) for item in invoice["items"]]}
    with _seen_lock:
        issues = match(invoice, _seen_numbers)
        _seen_numbers.add(invoice["invoice_number"])

    try:
        results = [{"issue": issue, "decision": decide(invoice, issue)} for issue in issues]
    except Exception as exc:
        logger.exception("Could not process invoice scenario %s", key)
        raise HTTPException(status_code=502, detail=f"Invoice processing failed: {exc}") from exc
    return {
        "invoice": {**invoice, "total": round(invoice_total(invoice), 2)},
        "status": "exception" if issues else "matched",
        "results": results,
    }


@app.post("/api/resolve")
def resolve(request: ResolveRequest) -> dict[str, Any]:
    try:
        record = retain_resolution(
            request.invoice,
            request.issue,
            request.action,
            request.reason,
            request.approver,
        )
    except Exception as exc:
        logger.exception("Could not retain reviewer resolution")
        raise HTTPException(status_code=503, detail=f"Could not retain resolution: {exc}") from exc
    return {"status": "retained", "record": record}


@app.post("/api/reset-session")
def reset_session() -> dict[str, str]:
    with _seen_lock:
        _seen_numbers.clear()
        _seen_numbers.update(INITIAL_SEEN_NUMBERS)
    return {"status": "reset"}


@app.get("/api/profile/{vendor_id}/{name}")
def profile(vendor_id: str, name: str) -> dict[str, str]:
    known_vendor = any(
        po["vendor_id"] == vendor_id and po["vendor_name"].casefold() == name.casefold()
        for po in PURCHASE_ORDERS.values()
    )
    if not known_vendor:
        raise HTTPException(status_code=404, detail="Vendor not found.")
    try:
        return {"vendor_id": vendor_id, "vendor_name": name, "profile": vendor_profile(name, vendor_id)}
    except Exception as exc:
        logger.exception("Could not reflect vendor profile")
        raise HTTPException(status_code=503, detail=f"Could not load vendor profile: {exc}") from exc


@app.get("/api/memory-log")
def memory_log() -> list[dict[str, str]]:
    return get_memory_log()
