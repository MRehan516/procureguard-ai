import streamlit as st
import requests
import pandas as pd

# Configure the page layout to be wide and modern
st.set_page_config(page_title="ProcureGuard AI", page_icon="🛡️", layout="wide")

# --- CUSTOM CSS HERO SECTION ---
st.markdown("""
<style>
    .hero-container {
        text-align: center;
        padding: 3rem 0;
        background: linear-gradient(135deg, #0e1117 0%, #1e2433 100%);
        border-radius: 15px;
        margin-bottom: 2rem;
        border: 1px solid #2e3440;
    }
    .hero-title {font-size: 3.5rem; font-weight: 800; color: #ffffff; margin-bottom: 0; padding-bottom: 0;}
    .hero-tagline {font-size: 1.2rem; color: #a3a8b8; margin-top: 0.5rem; font-weight: 300;}
</style>
<div class="hero-container">
    <h1 class="hero-title">🛡️ ProcureGuard AI</h1>
    <p class="hero-tagline">Deterministic AI for Financial Security. Stop paying for vendor hallucinations.</p>
</div>
""", unsafe_allow_html=True)

# --- NAVIGATION TABS ---
tab1, tab2, tab3 = st.tabs(["🧾 Live Audit Agent", "📊 Procurement Analytics", "⚙️ System Architecture"])

with tab1:
    st.markdown("### Upload Invoice for Verification")
    uploaded_file = st.file_uploader("Drop a PDF or image to cross-reference against Master Service Agreements (MSAs)", type=["pdf", "png", "jpg", "jpeg"])

    if st.button("Initialize Audit", type="primary", use_container_width=True):
        if uploaded_file is not None:
            with st.spinner("🤖 Extracting data & establishing consensus with Supabase MSAs..."):
                try:
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                    response = requests.post("http://127.0.0.1:8000/api/audit-invoice", files=files)

                    if response.status_code == 200:
                        result = response.json()

                        if result.get("status") == "success":
                            if result.get("vendor") == "Unknown":
                                st.warning("⚠️ " + result.get("message"))
                            else:
                                st.markdown("---")
                                col1, col2, col3, col4 = st.columns(4)
                                col1.metric("Verified Vendor", result.get("vendor"))
                                col2.metric("Extracted Invoice Amount", f"${result.get('extracted_amount'):.2f}")
                                col3.metric("MSA Contract Limit", f"${result.get('contract_limit'):.2f}")
                                col4.metric("AI Confidence", f"{result.get('confidence_score', 'N/A')}%")

                                st.markdown("<br>", unsafe_allow_html=True)

                                delta = result.get("delta")
                                if result.get("discrepancy_found"):
                                    st.error(f"🚨 OVERCHARGE DETECTED: Vendor billed ${delta:.2f} over the contracted limit! Immediate review required.")
                                else:
                                    st.success("✅ CONSENSUS REACHED: Invoice approved. Amount is within contract limits.")

                            # Raw Agent Trace Expander
                            with st.expander("⚙️ View Raw Agent Trace"):
                                st.json(result)

                        # HITL: Human Review Required
                        elif result.get("status") == "review_required":
                            st.markdown("---")
                            st.warning("⚠️ HUMAN REVIEW REQUIRED: Bypassing automated consensus.")
                            st.error(f"**Reason:** {result.get('reason')}")

                            # Show extracted data for context
                            col1, col2, col3 = st.columns(3)
                            col1.metric("Vendor", result.get("vendor", "Unknown"))
                            col2.metric("Extracted Amount", f"${result.get('extracted_amount', 0):.2f}")
                            col3.metric("AI Confidence", f"{result.get('confidence_score', 0)}%")

                            if result.get("currency"):
                                st.info(f"Detected Currency: **{result.get('currency')}**")

                            # Raw Agent Trace Expander
                            with st.expander("⚙️ View Raw Agent Trace"):
                                st.json(result)

                        elif result.get("status") == "warning":
                            st.warning(f"⚠️ {result.get('message')}")
                            with st.expander("⚙️ View Raw Agent Trace"):
                                st.json(result)

                        elif result.get("status") == "error":
                            st.error(f"Error: {result.get('message')}")

                        else:
                            st.error(f"Unexpected response: {result}")

                    else:
                        st.error(f"Server error: {response.status_code}")
                except Exception as e:
                    st.error(f"Connection error: {e}. Is the FastAPI server running?")
        else:
            st.warning("Please upload a file to begin the audit.")

with tab2:
    st.markdown("### Audit History & Analytics")
    st.markdown("Live data from the System of Record (Supabase audit_logs table).")

    try:
        analytics_response = requests.get("http://127.0.0.1:8000/api/analytics")
        if analytics_response.status_code == 200:
            analytics_data = analytics_response.json()
            records = analytics_data.get("data", [])

            if records:
                df = pd.DataFrame(records)

                # Summary metrics
                col1, col2, col3, col4 = st.columns(4)
                col1.metric("Total Audits", len(df))
                col2.metric("Approved", len(df[df["status"] == "approved"]))
                col3.metric("Overcharges", len(df[df["status"] == "overcharged"]))
                col4.metric("Pending Review", len(df[df["status"] == "review_required"]))

                st.markdown("---")

                # Financial metrics
                col1, col2 = st.columns(2)
                total_savings = df[df['delta'] > 0]['delta'].sum()
                col1.metric("Total Overcharges Blocked", f"${total_savings:.2f}")
                total_approved = df[df['status'] == 'approved']['extracted_amount'].sum()
                col2.metric("Total Approved Spend", f"${total_approved:.2f}")

                st.markdown("---")

                # Chart comparing extracted amount vs contract limit (exclude review_required with 0 limits)
                st.markdown("#### Extracted Amount vs. Contract Limit by Vendor")
                chart_df = df[df["contract_limit"] > 0][["vendor_name", "extracted_amount", "contract_limit"]].copy()
                if not chart_df.empty:
                    chart_df = chart_df.set_index("vendor_name")
                    st.bar_chart(chart_df, color=["#D22B2B", "#17B169"])
                else:
                    st.info("No completed audits with contract data to chart yet.")

                # Full audit log table
                st.markdown("#### Full Audit Log")
                st.dataframe(df, use_container_width=True)
            else:
                st.metric("Audits Processed", "0")
                st.info("No audits processed yet. Upload an invoice in the Live Audit Agent tab to get started.")
        else:
            st.error(f"Failed to fetch analytics: {analytics_response.status_code}")
    except Exception as e:
        st.error(f"Connection error: {e}. Is the FastAPI server running?")

with tab3:
    st.markdown("### Data Flow & Hallucination Mitigation")
    st.markdown("By strictly defining the JSON output and cross-referencing against PostgreSQL, we eliminate the risk of conversational AI hallucinations.")

    st.code("""
    [User Uploads Invoice]
          ↓
    [FastAPI Backend]
          ↓ (Raw File Bytes)
    [Gemini 2.5 Flash] → Extracts strict JSON: {"vendor", "total", "currency", "confidence"}
          ↓
    [HITL Safety Checks]
      ├── Confidence < 85%? → ⚠️ REVIEW REQUIRED
      ├── Currency ≠ USD?   → ⚠️ REVIEW REQUIRED
      └── Vendor not in DB? → ⚠️ REVIEW REQUIRED
          ↓
    [Supabase DB] → Queries Master Service Agreement (MSA) Limits
          ↓
    [Python Logic] → Calculates Delta (Invoice - Contract Limit)
          ↓
    [Supabase DB] → Logs ALL outcomes to audit_logs table
          ↓
    [Streamlit UI] → Renders Red/Green/Yellow Consensus Alert
    """, language="text")

    st.markdown("### HITL Safety Triggers")
    st.markdown("""
    | Trigger | Threshold | Action |
    |---------|-----------|--------|
    | Low Confidence | < 85% | Human review required |
    | Currency Mismatch | Not USD | Human review required |
    | Unknown Vendor | Not in MSA DB | Human review required |
    | Overcharge | Delta > 0 | Flag for finance team |
    """)
