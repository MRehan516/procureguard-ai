# 🛡️ ProcureGuard AI

An agentic AI pipeline designed to eliminate Large Language Model (LLM) hallucinations in enterprise financial auditing through deterministic consensus and Human-in-the-Loop (HITL) safety gates.

## The Situation
Enterprise procurement teams process thousands of invoices daily, losing capital to undetected vendor overcharges. While standard vision-language models can parse document text, they are inherently probabilistic and prone to hallucinating numbers, currencies, or vendor names. In the financial sector, a hallucinated "approved" status is a catastrophic risk.

## The Architectural Solution
ProcureGuard acts as an autonomous auditor that mathematically grounds an LLM's visual extraction against a rigid, external System of Record before any transaction is approved. 

We engineered a decoupled microservice architecture:
* **Frontend:** Streamlit enterprise dashboard for live telemetry and HITL resolution.
* **Backend API:** FastAPI to handle asynchronous processing and enforce strict logic gates.
* **Vision Engine:** Google Gemini 2.5 Flash, prompted for strict JSON output including a self-assessed `confidence_score`.
* **Consensus Database:** Supabase (PostgreSQL) ledger storing Master Service Agreements (MSAs).

## HITL Safety & Hallucination Mitigation
Instead of trusting the LLM blindly, the Python backend intercepts the JSON output and executes three deterministic safety checks prior to calculating financial deltas:
1. **Confidence Threshold:** If the AI's confidence is < 85% (e.g., degraded image quality), the pipeline halts.
2. **Currency Matching:** If the extracted currency does not match the MSA, the pipeline halts.
3. **Entity Validation:** If the vendor is not explicitly verified in the PostgreSQL database, the pipeline halts.

Anomalies are safely quarantined in a `review_required` state, ensuring zero hallucinated math corrupts the audit ledger.

## Setup Instructions
1. Clone the repository.
2. Install dependencies: `pip install -r requirements.txt`
3. Configure `.env` with `GEMINI_API_KEY`, `SUPABASE_URL`, and `SUPABASE_KEY`.
4. Run backend: `python main.py`
5. Run frontend: `streamlit run app.py`