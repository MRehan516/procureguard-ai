"""
seed_test_data.py - One-time script to populate Supabase with test data for ProcureGuard AI demo.

Creates 20 audit records:
- 17 clean (amount <= limit, USD, exact vendor match) -> status: "approved"
- 3 deliberate failures to trigger deterministic safety gates:
  1. Amount 12% over contract limit -> status: "review_required"
  2. Currency is EUR instead of USD -> status: "review_required"
  3. Vendor name mismatch -> status: "review_required"

Run once: python seed_test_data.py
"""

import os
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ============================================================================
# VENDOR CONTRACTS (MSA Database)
# ============================================================================
vendor_contracts = [
    {"vendor_name": "Acme Corp", "max_allowed_amount": 5000.00},
    {"vendor_name": "TechFlow Solutions", "max_allowed_amount": 12000.00},
    {"vendor_name": "DataSync Inc", "max_allowed_amount": 8500.00},
    {"vendor_name": "CloudNine Services", "max_allowed_amount": 15000.00},
    {"vendor_name": "Pinnacle Consulting", "max_allowed_amount": 25000.00},
    {"vendor_name": "BlueSky Logistics", "max_allowed_amount": 7500.00},
    {"vendor_name": "GreenLeaf Supplies", "max_allowed_amount": 3200.00},
    {"vendor_name": "Nexus Engineering", "max_allowed_amount": 18000.00},
    {"vendor_name": "Quantum Analytics", "max_allowed_amount": 22000.00},
    {"vendor_name": "Swift Deliveries", "max_allowed_amount": 4500.00},
    {"vendor_name": "Vertex Software", "max_allowed_amount": 35000.00},
    {"vendor_name": "Horizon Media", "max_allowed_amount": 9000.00},
    {"vendor_name": "Atlas Manufacturing", "max_allowed_amount": 28000.00},
    {"vendor_name": "Spark Electric", "max_allowed_amount": 6000.00},
    {"vendor_name": "Pacific Traders", "max_allowed_amount": 11000.00},
    {"vendor_name": "Summit Financial", "max_allowed_amount": 40000.00},
    {"vendor_name": "Riverdale Printing", "max_allowed_amount": 2800.00},
    # Extra vendor for mismatch test (contract exists for "Acme Global" but invoice says "Acme Corp")
    {"vendor_name": "Acme Global", "max_allowed_amount": 7000.00},
]

# ============================================================================
# AUDIT LOGS - 17 CLEAN RECORDS
# ============================================================================
clean_audits = [
    # All these pass: amount <= limit, USD currency, exact vendor match
    {"vendor_name": "Acme Corp", "extracted_amount": 4500.00, "contract_limit": 5000.00, "delta": -500.00, "status": "approved"},
    {"vendor_name": "TechFlow Solutions", "extracted_amount": 11000.00, "contract_limit": 12000.00, "delta": -1000.00, "status": "approved"},
    {"vendor_name": "DataSync Inc", "extracted_amount": 8500.00, "contract_limit": 8500.00, "delta": 0.00, "status": "approved"},
    {"vendor_name": "CloudNine Services", "extracted_amount": 12500.00, "contract_limit": 15000.00, "delta": -2500.00, "status": "approved"},
    {"vendor_name": "Pinnacle Consulting", "extracted_amount": 24000.00, "contract_limit": 25000.00, "delta": -1000.00, "status": "approved"},
    {"vendor_name": "BlueSky Logistics", "extracted_amount": 6800.00, "contract_limit": 7500.00, "delta": -700.00, "status": "approved"},
    {"vendor_name": "GreenLeaf Supplies", "extracted_amount": 2900.00, "contract_limit": 3200.00, "delta": -300.00, "status": "approved"},
    {"vendor_name": "Nexus Engineering", "extracted_amount": 17500.00, "contract_limit": 18000.00, "delta": -500.00, "status": "approved"},
    {"vendor_name": "Quantum Analytics", "extracted_amount": 19000.00, "contract_limit": 22000.00, "delta": -3000.00, "status": "approved"},
    {"vendor_name": "Swift Deliveries", "extracted_amount": 4200.00, "contract_limit": 4500.00, "delta": -300.00, "status": "approved"},
    {"vendor_name": "Vertex Software", "extracted_amount": 32000.00, "contract_limit": 35000.00, "delta": -3000.00, "status": "approved"},
    {"vendor_name": "Horizon Media", "extracted_amount": 8750.00, "contract_limit": 9000.00, "delta": -250.00, "status": "approved"},
    {"vendor_name": "Atlas Manufacturing", "extracted_amount": 25000.00, "contract_limit": 28000.00, "delta": -3000.00, "status": "approved"},
    {"vendor_name": "Spark Electric", "extracted_amount": 5500.00, "contract_limit": 6000.00, "delta": -500.00, "status": "approved"},
    {"vendor_name": "Pacific Traders", "extracted_amount": 10000.00, "contract_limit": 11000.00, "delta": -1000.00, "status": "approved"},
    {"vendor_name": "Summit Financial", "extracted_amount": 38000.00, "contract_limit": 40000.00, "delta": -2000.00, "status": "approved"},
    {"vendor_name": "Riverdale Printing", "extracted_amount": 2500.00, "contract_limit": 2800.00, "delta": -300.00, "status": "approved"},
]

# ============================================================================
# AUDIT LOGS - 3 DELIBERATE FAILURES (Trigger Deterministic Safety Gates)
# ============================================================================
failure_audits = [
    # FAILURE 1: Amount is 12% over the contract limit ($5600 vs $5000 limit)
    {
        "vendor_name": "Acme Corp",
        "extracted_amount": 5600.00,  # 12% over $5000 limit
        "contract_limit": 5000.00,
        "delta": 600.00,
        "status": "review_required"
    },
    # FAILURE 2: Currency mismatch (EUR instead of USD)
    # Note: In real scenario, this would be caught before DB comparison
    # We log it as review_required with contract_limit=0 (couldn't proceed)
    {
        "vendor_name": "TechFlow Solutions",
        "extracted_amount": 9500.00,
        "contract_limit": 0.0,  # Stopped before contract lookup due to currency
        "delta": 0.0,
        "status": "review_required"
    },
    # FAILURE 3: Vendor name mismatch (invoice says "Acme Corp" but should be "Acme Global")
    # This simulates LLM extracting slightly wrong vendor name
    {
        "vendor_name": "Acme Global (Mismatch: Invoice said 'Acme Corp')",
        "extracted_amount": 6500.00,
        "contract_limit": 7000.00,
        "delta": -500.00,
        "status": "review_required"
    },
]


def seed_vendor_contracts():
    """Insert vendor contracts into the MSA database."""
    print("\n[Seed] Inserting vendor contracts...")
    for contract in vendor_contracts:
        try:
            supabase.table("vendor_contracts").upsert(contract, on_conflict="vendor_name").execute()
            print(f"  ✓ {contract['vendor_name']}: ${contract['max_allowed_amount']:.2f}")
        except Exception as e:
            print(f"  ✗ {contract['vendor_name']}: {e}")
    print(f"[Seed] Inserted {len(vendor_contracts)} vendor contracts.")


def seed_audit_logs():
    """Insert audit log records (17 clean + 3 failures)."""
    print("\n[Seed] Inserting clean audit logs...")
    for audit in clean_audits:
        try:
            supabase.table("audit_logs").insert(audit).execute()
            print(f"  ✓ {audit['vendor_name']}: ${audit['extracted_amount']:.2f} [{audit['status']}]")
        except Exception as e:
            print(f"  ✗ {audit['vendor_name']}: {e}")

    print("\n[Seed] Inserting FAILURE audit logs (to test safety gates)...")
    for i, audit in enumerate(failure_audits, 1):
        try:
            supabase.table("audit_logs").insert(audit).execute()
            failure_type = ["Amount 12% Over Limit", "Currency Mismatch (EUR)", "Vendor Name Mismatch"][i-1]
            print(f"  ⚠ FAILURE {i} ({failure_type}): {audit['vendor_name']} [{audit['status']}]")
        except Exception as e:
            print(f"  ✗ FAILURE {i}: {e}")

    total = len(clean_audits) + len(failure_audits)
    print(f"\n[Seed] Inserted {total} audit logs ({len(clean_audits)} clean, {len(failure_audits)} failures).")


def main():
    print("=" * 60)
    print("ProcureGuard AI - Test Data Seeder")
    print("=" * 60)

    seed_vendor_contracts()
    seed_audit_logs()

    print("\n" + "=" * 60)
    print("SEED COMPLETE!")
    print("=" * 60)
    print(f"""
Summary:
  • Vendor Contracts: {len(vendor_contracts)} records
  • Audit Logs: {len(clean_audits) + len(failure_audits)} records
    - Clean (approved): {len(clean_audits)}
    - Failures (review_required): {len(failure_audits)}

Failure Cases for Demo:
  1. Amount Overcharge: Acme Corp billed $5,600 (12% over $5,000 limit)
  2. Currency Mismatch: TechFlow Solutions invoice in EUR (not USD)
  3. Vendor Mismatch: Invoice says "Acme Corp" but contract is "Acme Global"

Run the Streamlit app to see the data in the Analytics tab!
    """)


if __name__ == "__main__":
    main()
