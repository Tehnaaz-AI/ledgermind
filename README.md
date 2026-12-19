# LedgerMind

https://dev.to/tehnaazai/how-i-built-vendor-profiles-from-invoice-mismatches-with-hindsight-eij

LedgerMind is a small accounts-payable exception agent. It checks demo invoices against purchase orders, asks Groq to decide how to handle discrepancies, and uses Hindsight to recall vendor-specific resolutions and retain reviewer decisions. Its central demo is learning that a renewed contract explains one vendor's price variance, then citing that resolution for a later invoice.

The included invoices, purchase orders, vendor names, and resolutions are synthetic. Invoice lines are used for matching and sent to the model as current-request context; raw invoices are never retained in Hindsight.

## Architecture

```text
Browser (static/index.html)
        |
        v
FastAPI (app.py) ---- three-way match (matching.py) ---- demo data (data.py)
        |                         |
        v                         v
decision policy (agent.py) <--- Hindsight recall/reflect/retain (memory.py)
        |                                ^
        v                                |
  Groq JSON mode                  reviewer resolutions / seed.py
```

## Setup

Requires Python 3.10 or newer and credentials for Groq and Hindsight.

1. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install dependencies and prepare configuration:

   ```powershell
   python -m pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

   Fill `GROQ_API_KEY`, `HINDSIGHT_URL`, and `HINDSIGHT_API_KEY` in `.env`. The `.env` file is ignored by Git. Set `BANK_ID` to a new bank identifier for a clean demo; it defaults to `ledgermind`. `RETAIN_WAIT_SECONDS` defaults to 3 seconds.

3. Start the server:

   ```powershell
   uvicorn app:app --reload
   ```

   Open <http://127.0.0.1:8000>. To load the optional background examples into Hindsight, run `python seed.py` before starting the demo.

## How Hindsight memory is used

- **Retain:** A reviewer resolution creates one short record with the vendor name and ID, invoice number, discrepancy, PO, action, reason, and approver. No full invoice or line-item payload is retained. The app waits `RETAIN_WAIT_SECONDS` (3 seconds by default) after each retain before proceeding.
- **Recall:** Before deciding each discrepancy, the agent queries Hindsight with both the current vendor name and vendor ID. Returned memories are filtered again in application code; a record without the exact current vendor ID is discarded.
- **Reflect:** The vendor profile action calls Hindsight reflect with the vendor name and ID to summarize discrepancy patterns and past approvals or rejections.
- **No citation, no automation:** Automatic approval and blocking are rejected in code unless the decision cites at least one exact case returned by recall. With no history, the agent escalates. Invoices totaling more than ₹500,000 always escalate.
- **Inspecting activity:** The UI shows recent retain, recall, and reflect events. On the first Hindsight response, the server logs the raw response shape once to help inspect SDK output.

The recall/reflect adapter accepts common `.results`, `.text`, list, and string response shapes. If the Hindsight SDK is not configured, recall safely returns no cases (so the agent escalates); retain and profile requests return explicit API errors.

## Assumptions

- Demo purchase orders and invoices are single-line examples; matching compares their first line. Displayed totals are quantity × unit price in INR, with no separate GST calculation.
- `INV-8810` is pre-marked as processed at session start so the Kaveri scenario is a duplicate. Resetting the session restores that marker.
- Hindsight may split a retained record into separate memory facts. The supplied reviewer reason is kept intact and the vendor name/ID is repeated inside that reason so recalled resolution facts can still pass the vendor-ID guardrail.

## Demo script

Run `python seed.py` first for the non-live vendor examples and Kaveri Logistics duplicate history, then:

1. Process `sharma_1`; it should escalate because Sharma Traders has no history yet.
2. Approve with reason `vendor applied revised rate from renewed contract`. This resolution is retained after the configured wait.
3. Process `sharma_2`; with the Groq and Hindsight services available, it should auto-approve and cite the first resolution.
4. Process `sharma_trading_variance`; it should escalate because V002 is not allowed to use V001's memory, despite the similar vendor name.
5. Process `kaveri_dup`; after seeding, the two Kaveri duplicate rejections should support a block decision.
6. Open Vendor profile for Sharma Traders to see Hindsight reflect the learned pattern.

The first run of any scenario adds its invoice number to the in-process session set. `POST /api/reset-session` clears the set and restores the preprocessed duplicate marker for `INV-8810`. For a fully fresh memory demo, choose a new `BANK_ID` and seed it again.

The expected decisions for steps 3 and 5 depend on valid service credentials, model availability, and Hindsight returning the retained records. Groq errors are retried once with `qwen/qwen3-32b`; if both attempts fail, the safe result is escalation.

## API

- `GET /api/invoices` — demo scenarios and calculated totals.
- `POST /api/process/{key}` — match and decide each discrepancy.
- `POST /api/resolve` — retain a reviewer resolution.
- `POST /api/reset-session` — reset processed invoice numbers.
- `GET /api/profile/{vendor_id}/{name}` — reflect a vendor profile.
- `GET /api/memory-log` — latest 20 in-process memory events.

## Project structure

```text
app.py              FastAPI routes and session-level duplicate tracking
agent.py            Groq JSON decisions and supporting-history safeguards
data.py             Synthetic vendors, purchase orders, and demo invoices
matching.py         Purchase-order and invoice comparison
memory.py           Hindsight integration, filtering, and event log
seed.py             Optional non-live-vendor memory seeding
static/index.html   Single-page dashboard (vanilla HTML/CSS/JS)
requirements.txt    Python dependencies
.env.example        Configuration template
```
