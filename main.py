import os
import json
from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from dotenv import load_dotenv
from google import genai
from google.genai import types
from supabase import create_client, Client

# Load the secret keys from the .env vault
load_dotenv()

app = FastAPI(title="ProcureGuard AI API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Gemini
try:
    client = genai.Client()
except Exception as e:
    print(f"Error initializing Gemini: {e}")
    client = None

# Initialize Supabase
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Valid USD currency identifiers
VALID_USD_CURRENCIES = ["USD", "US Dollar", "$", "US Dollars", "U.S. Dollar"]


def deterministic_safety_check(extracted_data: dict, contract_data: dict) -> tuple[bool, str | None]:
    """
    Deterministic safety gate that does NOT rely on LLM self-reported confidence.
    Compares extracted invoice data against the database contract using hard math.

    Args:
        extracted_data: {"vendor_name": str, "amount": float, "currency": str}
        contract_data: {"vendor_name": str, "max_allowed_amount": float}

    Returns:
        (is_safe: bool, failure_reason: str | None)
        - (True, None) if all checks pass
        - (False, reason) if any check fails
    """
    extracted_vendor = extracted_data.get("vendor_name", "").strip().lower()
    extracted_amount = float(extracted_data.get("amount", 0.0))
    extracted_currency = extracted_data.get("currency", "Unknown")

    contract_vendor = contract_data.get("vendor_name", "").strip().lower()
    contract_limit = float(contract_data.get("max_allowed_amount", 0.0))

    # Check 1: Currency must be valid USD
    if extracted_currency not in VALID_USD_CURRENCIES:
        return (False, f"Currency Mismatch. Invoice is in '{extracted_currency}', but contracts are in USD.")

    # Check 2: Amount must not exceed contract limit
    if extracted_amount > contract_limit:
        return (False, f"Amount Exceeds Limit. Invoice (${extracted_amount:.2f}) > Contract (${contract_limit:.2f}).")

    # Check 3: Vendor name must match exactly (case-insensitive)
    if extracted_vendor != contract_vendor:
        return (False, f"Vendor Mismatch. Extracted '{extracted_data.get('vendor_name')}' ≠ Contract '{contract_data.get('vendor_name')}'.")

    return (True, None)


@app.get("/")
def health_check():
    return {"status": "Active", "agent": "ProcureGuard API is running."}


@app.get("/api/analytics")
def get_analytics():
    """Fetch all audit logs for analytics dashboard."""
    try:
        response = supabase.table("audit_logs").select("*").execute()
        return {"status": "success", "data": response.data}
    except Exception as e:
        print(f"[Error] Analytics fetch failed: {str(e)}")
        return {"status": "error", "message": str(e), "data": []}


@app.post("/api/audit-invoice")
async def audit_invoice(file: UploadFile = File(...)):
    print(f"\n[Agent] Received file: {file.filename}")

    if not client:
        return {"status": "error", "message": "Gemini API key missing or invalid."}

    try:
        # 1. Read file bytes
        file_bytes = await file.read()

        # 2. Strict JSON Instructions (no confidence score - we use deterministic checks)
        prompt = """
        You are an expert financial auditor. Analyze this document and extract invoice details.

        You MUST return ONLY a valid JSON object. Do not include any markdown formatting, backticks, or conversational text.

        Required fields:
        - vendor_name: The company or entity issuing the invoice (exact name as shown)
        - total_amount: The total amount due (numeric value only, no currency symbols)
        - currency: The currency of the invoice (e.g., "USD", "EUR", "GBP", "CAD")

        If the document is not an invoice, return:
        {"vendor_name": "Unknown", "total_amount": 0.0, "currency": "Unknown"}

        Example Output:
        {"vendor_name": "Acme Corp", "total_amount": 500.00, "currency": "USD"}
        """

        # 3. Send to Gemini 2.5 Flash
        print("[Agent] Sending document to Gemini 2.5...")
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=[
                types.Part.from_bytes(
                    data=file_bytes,
                    mime_type=file.content_type or "application/pdf"
                ),
                prompt
            ]
        )

        # 4. Parse JSON
        raw_text = response.text.strip()
        if raw_text.startswith("```json"):
            raw_text = raw_text[7:-3].strip()
        elif raw_text.startswith("```"):
            raw_text = raw_text[3:-3].strip()

        ai_data = json.loads(raw_text)
        vendor_name = ai_data.get("vendor_name", "Unknown")
        extracted_amount = float(ai_data.get("total_amount", 0.0))
        currency = ai_data.get("currency", "Unknown")

        print(f"[Agent] Extracted: {vendor_name} - {currency} {extracted_amount}")

        # Edge Case: Not an invoice
        if vendor_name == "Unknown":
            supabase.table("audit_logs").insert({
                "vendor_name": "Unknown",
                "extracted_amount": 0.0,
                "contract_limit": 0.0,
                "delta": 0.0,
                "status": "review_required"
            }).execute()
            return {
                "status": "review_required",
                "reason": "Document is not a valid invoice.",
                "vendor": "Unknown",
                "extracted_amount": 0.0,
                "currency": currency,
                "contract_limit": 0.0,
                "delta": 0.0
            }

        # 5. Query Database FIRST (needed for deterministic check)
        print(f"[Database] Checking contract for {vendor_name}...")
        db_response = supabase.table("vendor_contracts").select("*").eq("vendor_name", vendor_name).execute()
        records = db_response.data

        if not records:
            # Vendor not found in DB - HITL required
            print(f"[Safety] Vendor not found in MSA database: {vendor_name}")
            supabase.table("audit_logs").insert({
                "vendor_name": vendor_name,
                "extracted_amount": extracted_amount,
                "contract_limit": 0.0,
                "delta": 0.0,
                "status": "review_required"
            }).execute()
            return {
                "status": "review_required",
                "reason": f"Vendor '{vendor_name}' not found in MSA database.",
                "vendor": vendor_name,
                "extracted_amount": extracted_amount,
                "currency": currency,
                "contract_limit": 0.0,
                "delta": 0.0
            }

        # 6. DETERMINISTIC SAFETY CHECK (replaces LLM confidence check)
        contract_record = records[0]
        contract_limit = float(contract_record["max_allowed_amount"])

        extracted_data = {
            "vendor_name": vendor_name,
            "amount": extracted_amount,
            "currency": currency
        }
        contract_data = {
            "vendor_name": contract_record["vendor_name"],
            "max_allowed_amount": contract_limit
        }

        is_safe, failure_reason = deterministic_safety_check(extracted_data, contract_data)

        if not is_safe:
            print(f"[Safety] Deterministic check failed: {failure_reason}")
            supabase.table("audit_logs").insert({
                "vendor_name": vendor_name,
                "extracted_amount": extracted_amount,
                "contract_limit": contract_limit,
                "delta": extracted_amount - contract_limit,
                "status": "review_required"
            }).execute()
            return {
                "status": "review_required",
                "reason": failure_reason,
                "vendor": vendor_name,
                "extracted_amount": extracted_amount,
                "currency": currency,
                "contract_limit": contract_limit,
                "delta": round(extracted_amount - contract_limit, 2)
            }

        # 7. All checks passed - Invoice is within limits
        delta = extracted_amount - contract_limit

        print(f"[Database] Logging approved audit to audit_logs...")
        supabase.table("audit_logs").insert({
            "vendor_name": vendor_name,
            "extracted_amount": extracted_amount,
            "contract_limit": contract_limit,
            "delta": delta,
            "status": "approved"
        }).execute()

        return {
            "status": "success",
            "discrepancy_found": False,
            "message": "Audit complete. All deterministic safety checks passed.",
            "vendor": vendor_name,
            "extracted_amount": extracted_amount,
            "currency": currency,
            "contract_limit": contract_limit,
            "delta": round(delta, 2)
        }

    except Exception as e:
        print(f"[Error] {str(e)}")
        return {"status": "error", "message": str(e)}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
