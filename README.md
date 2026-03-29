# 🛡️ ProcureGuard AI

> An agentic AI pipeline that eliminates LLM hallucinations in enterprise 
> financial auditing through deterministic consensus and HITL safety gates.



![Python](https://img.shields.io/badge/Python-3.11-blue)




![FastAPI](https://img.shields.io/badge/FastAPI-0.110-green)




![Supabase](https://img.shields.io/badge/Supabase-PostgreSQL-orange)




![Gemini](https://img.shields.io/badge/Gemini-2.5_Flash-purple)




![Streamlit](https://img.shields.io/badge/Frontend-Streamlit-red)



---

## The Problem

Enterprise procurement teams process thousands of invoices daily, silently 
losing capital to vendor overcharges. Standard LLM-based invoice parsers are 
probabilistic — they hallucinate numbers, misread currencies, and fabricate 
vendor names. In financial compliance, a single hallucinated "approved" is a 
catastrophic liability.

## The Solution: Deterministic Consensus Architecture

ProcureGuard strips the LLM of all decision-making power. Gemini 2.5 Flash 
is used **only** for what LLMs are good at — reading unstructured text and 
returning structured JSON. Every financial decision is made by hard Python 
logic running against a secure PostgreSQL ledger.

The LLM never approves or rejects. The math does.

---

## Architecture
Invoice (PDF/Image)
│
▼
┌─────────────────┐
│  Gemini 2.5     │  ← Extracts: vendor, amount, currency, line items
│  Flash (Vision) │  ← Returns: strict JSON only, no decisions
└────────┬────────┘
│ JSON payload
▼
┌─────────────────────────────────────┐
│     FastAPI Deterministic Gate      │
│                                     │
│  1. Field Completeness Check        │
│     → All 4 required fields must    │
│       be non-null & correctly typed │
│                                     │
│  2. Currency Matching               │
│     → Extracted currency == MSA     │
│                                     │
│  3. Vendor Authentication           │
│     → Vendor string-matched in DB   │
│                                     │
│  4. Limit Verification              │
│     → Amount ≤ contract_limit       │
└────────┬──────────────┬─────────────┘
│              │
PASS           FAIL
│              │
▼              ▼
Auto-Approved   HITL Quarantine
→ Supabase log  → Human review queue
→ Exact delta flagged
---

## Tech Stack

| Layer | Technology | Role |
|---|---|---|
| Vision Engine | Google Gemini 2.5 Flash | Unstructured → JSON extraction |
| Backend API | FastAPI + Python | Deterministic safety gate |
| System of Record | Supabase (PostgreSQL) | MSAs, contract limits, audit log |
| Orchestration | Airia Agent Studio | Workflow sequencing + HITL routing |
| Frontend | Streamlit | AP dashboard + live telemetry |

---

## Key Features

### Zero-Trust AI Gate
Three hard checks run before any financial decision is made. None of them 
ask the AI for its opinion. If any check fails, the invoice is quarantined 
immediately with an exact explanation of which check failed and why.

### Field Completeness Validation
Before touching numbers, the backend verifies that all four required JSON 
fields (`vendor_name`, `extracted_amount`, `currency`, `line_items`) are 
present and correctly typed. A malformed or incomplete extraction is treated 
the same as a failed audit — it goes to human review.

### Immutable Audit Logging
Every invoice action — auto-approved or flagged — is permanently logged with 
timestamp, vendor, extracted amount, contract limit, and delta. This proves 
the ROI of the system in real time (Total Overcharges Blocked vs Total 
Approved Spend).

### Vendor Risk Intelligence
The analytics engine aggregates audit log history to assign a dynamic Vendor 
Risk Score — 🟢 Low / 🟡 Medium / 🔴 High — based on past overcharge 
patterns, giving CFOs actionable intelligence for contract renegotiations.

---

 ## Setup

1. Clone the repository
   ```bash
   git clone https://github.com/MRehan516/procureguard-ai.git
   cd procureguard-ai
Install dependencies
pip install -r requirements.txt
Configure environment — create a .env file with these three keys:
GEMINI_API_KEY
SUPABASE_URL
SUPABASE_KEY
Run backend
python main.py
Run frontend
streamlit run app.py