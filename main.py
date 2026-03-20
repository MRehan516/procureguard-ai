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

        # 2. Strict JSON Instructions with Confidence & Currency
        prompt = """
        You are an expert financial auditor. Analyze this document and extract invoice details.

        You MUST return ONLY a valid JSON object. Do not include any markdown formatting, backticks, or conversational text.

        Required fields:
        - vendor_name: The company or entity issuing the invoice
        - total_amount: The total amount due (numeric value only, no currency symbols)
        - currency: The currency of the invoice (e.g., "USD", "EUR", "GBP", "CAD")
        - confidence_score: Your confidence in the extraction accuracy (0-100). Lower this score if:
          * The image is blurry, rotated, or partially obscured
          * Text is hard to read or ambiguous
          * The document format is unusual or unclear

        If the document is not an invoice, return:
        {"vendor_name": "Unknown", "total_amount": 0.0, "currency": "Unknown", "confidence_score": 0}

        Example Output:
        {"vendor_name": "Acme Corp", "total_amount": 500.00, "currency": "USD", "confidence_score": 95}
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
        confidence_score = int(ai_data.get("confidence_score", 0))

        print(f"[Agent] Extracted: {vendor_name} - {currency} {extracted_amount} (Confidence: {confidence_score}%)")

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
                "confidence_score": confidence_score,
                "contract_limit": 0.0,
                "delta": 0.0
            }

        # 5. HITL Safety Check: Low Confidence
        if confidence_score < 85:
            print(f"[Safety] Low confidence score: {confidence_score}%")
            supabase.table("audit_logs").insert({
                "vendor_name": vendor_name,
                "extracted_amount": extracted_amount,
                "contract_limit": 0.0,
                "delta": 0.0,
                "status": "review_required"
            }).execute()
            return {
                "status": "review_required",
                "reason": f"Low AI Confidence ({confidence_score}%). Image may be blurry or text is unclear.",
                "vendor": vendor_name,
                "extracted_amount": extracted_amount,
                "currency": currency,
                "confidence_score": confidence_score,
                "contract_limit": 0.0,
                "delta": 0.0
            }

        # 6. HITL Safety Check: Currency Mismatch
        if currency not in VALID_USD_CURRENCIES:
            print(f"[Safety] Currency mismatch: {currency}")
            supabase.table("audit_logs").insert({
                "vendor_name": vendor_name,
                "extracted_amount": extracted_amount,
                "contract_limit": 0.0,
                "delta": 0.0,
                "status": "review_required"
            }).execute()
            return {
                "status": "review_required",
                "reason": f"Currency Mismatch. Invoice is in {currency}, but contracts are in USD.",
                "vendor": vendor_name,
                "extracted_amount": extracted_amount,
                "currency": currency,
                "confidence_score": confidence_score,
                "contract_limit": 0.0,
                "delta": 0.0
            }

        # 7. Query Database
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
                "confidence_score": confidence_score,
                "contract_limit": 0.0,
                "delta": 0.0
            }

        # 8. Consensus & Logic
        contract_limit = float(records[0]["max_allowed_amount"])
        delta = extracted_amount - contract_limit
        is_overcharged = delta > 0

        # 9. Log to audit_logs table
        print(f"[Database] Logging audit to audit_logs...")
        supabase.table("audit_logs").insert({
            "vendor_name": vendor_name,
            "extracted_amount": extracted_amount,
            "contract_limit": contract_limit,
            "delta": delta,
            "status": "approved" if not is_overcharged else "overcharged"
        }).execute()

        return {
            "status": "success",
            "discrepancy_found": is_overcharged,
            "message": "Audit complete.",
            "vendor": vendor_name,
            "extracted_amount": extracted_amount,
            "currency": currency,
            "confidence_score": confidence_score,
            "contract_limit": contract_limit,
            "delta": round(delta, 2)
        }

    except Exception as e:
        print(f"[Error] {str(e)}")
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
