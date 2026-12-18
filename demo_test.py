"""Exercise the requested LedgerMind demo sequence against a running API."""

import json
import sys
import time
import urllib.error
import urllib.request
from typing import Any

BASE_URL = "http://127.0.0.1:8000"
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def request_json(path: str, method: str = "GET", payload: dict[str, Any] | None = None) -> tuple[Any, float]:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=body,
        method=method,
        headers={"Content-Type": "application/json"} if body is not None else {},
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {path}: HTTP {error.code}: {detail}") from error
    return data, time.monotonic() - started


def report(step: str, response: dict[str, Any], elapsed: float) -> None:
    if "results" in response:
        invoice = response.get("invoice", {})
        results = response["results"] or [{
            "issue": {"type": "matched", "detail": "No discrepancy."},
            "decision": {
                "action": "matched",
                "reason": "Invoice matches the purchase order.",
                "cited_cases": [],
                "memories_used": [],
            },
        }]
        for result in results:
            decision = result["decision"]
            print(json.dumps({
                "step": step,
                "vendor": invoice.get("vendor_name"),
                "vendor_id": invoice.get("vendor_id"),
                "invoice_number": invoice.get("invoice_number"),
                "issue": result.get("issue"),
                "action": decision.get("action"),
                "reason": decision.get("reason"),
                "cited_cases": decision.get("cited_cases", []),
                "memories_used": decision.get("memories_used", []),
                "elapsed_seconds": round(elapsed, 3),
            }, ensure_ascii=False))
    else:
        profile = response.get("profile", "")
        print(json.dumps({
            "step": step,
            "action": "reflect",
            "reason": profile,
            "cited_cases": [],
            "memories_used": [profile] if profile else [],
            "elapsed_seconds": round(elapsed, 3),
        }, ensure_ascii=False))


def main() -> None:
    reset, elapsed = request_json("/api/reset-session", "POST")
    print(json.dumps({"step": "reset-session", "status": reset["status"], "elapsed_seconds": round(elapsed, 3)}))

    first, elapsed = request_json("/api/process/sharma_1", "POST")
    report("a: sharma_1", first, elapsed)
    if not first.get("results"):
        raise RuntimeError("sharma_1 unexpectedly returned no discrepancy to resolve.")
    resolve_payload = {
        "invoice": first["invoice"],
        "issue": first["results"][0]["issue"],
        "action": "approved",
        "reason": "vendor applied revised rate from renewed contract",
        "approver": "Demo reviewer",
    }
    retained, elapsed = request_json("/api/resolve", "POST", resolve_payload)
    print(json.dumps({
        "step": "b: resolve",
        "action": resolve_payload["action"],
        "reason": resolve_payload["reason"],
        "cited_cases": [],
        "memories_used": [retained.get("record", "")],
        "elapsed_seconds": round(elapsed, 3),
    }, ensure_ascii=False))
    print("Waiting 4 seconds after /api/resolve before processing another invoice.")
    time.sleep(4)

    for step, key in (
        ("c: sharma_2", "sharma_2"),
        ("d: sharma_trading_variance", "sharma_trading_variance"),
        ("e: kaveri_dup", "kaveri_dup"),
    ):
        response, elapsed = request_json(f"/api/process/{key}", "POST")
        report(step, response, elapsed)

    profile, elapsed = request_json("/api/profile/V001/Sharma%20Traders")
    report("f: vendor profile", profile, elapsed)


if __name__ == "__main__":
    main()
