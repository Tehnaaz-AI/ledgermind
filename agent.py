"""LLM decision policy for invoice discrepancies."""

import json
import logging
import os
from typing import Any

from dotenv import load_dotenv

from matching import invoice_total
from memory import recall_history

load_dotenv()
logger = logging.getLogger(__name__)
PRIMARY_MODEL = "openai/gpt-oss-120b"
FALLBACK_MODEL = "qwen/qwen3-32b"
VALID_ACTIONS = {"auto_approve", "request_clarification", "escalate", "block"}


def _fallback(reason: str = "model error") -> dict[str, Any]:
    return {"action": "escalate", "reason": reason, "cited_cases": []}


def _parse_decision(content: str) -> dict[str, Any]:
    result = json.loads(content)
    if not isinstance(result, dict):
        raise ValueError("Model response must be a JSON object.")
    action = result.get("action")
    reason = result.get("reason")
    cited_cases = result.get("cited_cases")
    if action not in VALID_ACTIONS or not isinstance(reason, str) or not isinstance(cited_cases, list):
        raise ValueError("Model response is missing a valid action, reason, or cited_cases list.")
    return {"action": action, "reason": reason, "cited_cases": cited_cases}


def decide(invoice: dict[str, Any], issue: dict[str, str]) -> dict[str, Any]:
    history = recall_history(invoice, issue)
    if not history:
        decision = _fallback("no supporting history")
    elif invoice_total(invoice) > 500_000:
        decision = _fallback("high-value invoice requires human review")
    else:
        decision = None
        for model in (PRIMARY_MODEL, FALLBACK_MODEL):
            try:
                # The model name is selected per retry while sharing one strict prompt.
                decision = _ask_model_with_name(invoice, issue, history, model)
                break
            except Exception:
                logger.exception("Groq decision failed using model %s", model)
        if decision is None:
            decision = _fallback()

        cited_cases = [
            case for case in decision["cited_cases"]
            if isinstance(case, str) and case in history
        ]
        decision["cited_cases"] = cited_cases

        if issue["type"] == "duplicate":
            prior_duplicates = [
                case for case in history
                if "duplicate" in case.lower()
                and ("resolution: rejected" in case.lower() or "resolution: block" in case.lower())
            ]
            if prior_duplicates:
                decision = {
                    "action": "block",
                    "reason": "Prior duplicate invoices for this vendor were rejected.",
                    "cited_cases": prior_duplicates,
                }

        if decision["action"] in {"auto_approve", "block"} and not decision["cited_cases"]:
            decision["action"] = "escalate"
            decision["reason"] = "no supporting history"

    decision["memories_used"] = history
    return decision


def _ask_model_with_name(
    invoice: dict[str, Any], issue: dict[str, str], history: list[str], model: str
) -> dict[str, Any]:
    from groq import Groq

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    system_prompt = (
        "You are an accounts-payable exception reviewer. Decide how to handle ONE discrepancy "
        "using ONLY the provided past cases. Return JSON exactly with keys: action "
        "('auto_approve'|'request_clarification'|'escalate'|'block'), reason (string), and "
        "cited_cases (array containing exact past case texts used). Auto-approve only if similar "
        "past cases were approved for a reason that still applies. Block duplicates if past "
        "duplicates exist for this vendor. If there are no past cases, escalate. Never infer "
        "facts that are not in the case history or current discrepancy."
    )
    prompt = json.dumps(
        {
            "vendor_name": invoice["vendor_name"],
            "vendor_id": invoice["vendor_id"],
            "invoice_number": invoice["invoice_number"],
            "po_number": invoice["po_number"],
            "issue": issue,
            "past_cases": history,
        },
        ensure_ascii=False,
    )
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )
    content = response.choices[0].message.content
    if not content:
        raise ValueError("Model returned an empty response.")
    return _parse_decision(content)
