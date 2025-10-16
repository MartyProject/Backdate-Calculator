
# app.py
# Streamlit UI for the Investment Transaction Correction Calculator
# Run with: streamlit run app.py

import streamlit as st
import pandas as pd
from decimal import Decimal
from engine import normalize_table, propose_corrections, compute_pnl, summarize_by_instrument, Leg, rows_to_legs, legs_to_rows

st.set_page_config(page_title="Investment Transaction Correction Calculator", layout="wide")

st.title("Investment Transaction Correction Calculator")
st.caption(
    "Use this tool to compare **What has happened** vs **What should have happened**, "
    "and derive the **Corrective Action** (buy/sell units) and final **estimated profit or loss**. "
    "All prices are user-supplied; no external price feeds are used."
)

def empty_table():
    return pd.DataFrame([{
        "Bought/Sold": "",
        "Instrument Name": "",
        "Date": "",
        "Units": 0.0,
        "Price": 0.0,
        "Value": 0.0
    }])

def to_decimal_or_zero(x):
    try:
        return Decimal(str(x))
    except Exception:
        return Decimal("0")

# Initialize session state tables
for key in ["happened", "should", "corrections"]:
    if key not in st.session_state:
        st.session_state[key] = empty_table()

col1, col2 = st.columns(2, gap="large")

with col1:
    st.subheader("What has happened")
    st.markdown("Provide one or more executed legs that actually happened.")
    st.session_state["happened"] = st.data_editor(
        st.session_state["happened"],
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Bought/Sold": st.column_config.SelectboxColumn(options=["Buy", "Sell"], required=True),
            "Units": st.column_config.NumberColumn(format="%.2f", step=0.01),
            "Price": st.column_config.NumberColumn(format="%2f", step=0.01),
            "Value": st.column_config.NumberColumn(format="%.2f", step=0.01),
        },
        key="tbl_happened"
    )

with col2:
    st.subheader("What should have happened")
    st.markdown("Enter the intended trade(s) at the correct date and price.")
    st.session_state["should"] = st.data_editor(
        st.session_state["should"],
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Bought/Sold": st.column_config.SelectboxColumn(options=["Buy", "Sell"], required=True),
            "Units": st.column_config.NumberColumn(format="%.2f", step=0.01),
            "Price": st.column_config.NumberColumn(format="%.2f", step=0.01),
            "Value": st.column_config.NumberColumn(format="%.2f", step=0.01),
        },
        key="tbl_should"
    )

st.divider()

st.subheader("Corrective Action (auto-derived from unit differences, price/date set by you)")
st.markdown(
    "- The **Corrective Action** uses the *difference in units* between *Should* and *Happened*.\n"
    "- If `Delta Units` > 0 → **Buy** that many units. If `< 0` → **Sell** that many units.\n"
    "- Enter the **Price** and **Date** at which the correction will be processed; the app will compute the final P&L.\n"
    "- If units already match (`Delta Units = 0`) but prices differ, the app shows a **Price-Only Cash Adjustment Needed**."
)

colA, colB = st.columns([1,1], gap="small")
with colA:
    if st.button("Auto-generate corrective legs from unit differences"):
        try:
            happened_legs = normalize_table(st.session_state["happened"].to_dict("records"))
            should_legs = normalize_table(st.session_state["should"].to_dict("records"))
            corrections = propose_corrections(happened_legs, should_legs)
            if not corrections:
                st.info("Units already aligned across instruments. No corrective units required. You may still have a price-only cash adjustment.")
            # Turn to DataFrame for editing
            df_corr = pd.DataFrame([{
                "Bought/Sold": l.side,
                "Instrument Name": l.instrument,
                "Date": "",
                "Units": float(l.units),
                "Price": 0.0,
                "Value": 0.0
            } for l in corrections]) if corrections else empty_table()
            st.session_state["corrections"] = df_corr
        except Exception as e:
            st.error(f"Problem generating corrections: {e}")

with colB:
    if st.button("Clear corrective table"):
        st.session_state["corrections"] = empty_table()

st.session_state["corrections"] = st.data_editor(
    st.session_state["corrections"],
    num_rows="dynamic",
    use_container_width=True,
    column_config={
        "Bought/Sold": st.column_config.SelectboxColumn(options=["Buy", "Sell"], required=True),
        "Units": st.column_config.NumberColumn(format="%.2f", step=0.01),
        "Price": st.column_config.NumberColumn(format="%.2f", step=0.01),
        "Value": st.column_config.NumberColumn(format="%.2f", step=0.01),
    },
    key="tbl_corrections"
)

st.divider()

if st.button("Compute Estimated Profit / Loss"):
    try:
        happened_legs = normalize_table(st.session_state["happened"].to_dict("records"))
        should_legs = normalize_table(st.session_state["should"].to_dict("records"))
        corrections_legs = normalize_table(st.session_state["corrections"].to_dict("records"))

        # Recompute Value fields in corrections for display (Units * Price)
        for r in st.session_state["corrections"].to_dict("records"):
            try:
                u = Decimal(str(r.get("Units", 0)))
                p = Decimal(str(r.get("Price", 0)))
                r["Value"] = float((u * p))
            except Exception:
                r["Value"] = 0.0

        summary_rows = summarize_by_instrument(happened_legs, should_legs, corrections_legs)
        df_summary = pd.DataFrame(summary_rows)

        pnl = compute_pnl(happened_legs, should_legs, corrections_legs)

        st.subheader("By-instrument summary")
        st.dataframe(df_summary, use_container_width=True)

        st.subheader("Cash flow & P/L")
        colx, coly, colz, colw = st.columns(4)
        colx.metric("Cash Flow — Happened", f"{pnl['cashflow_happened']:+,.2f}")
        coly.metric("Cash Flow — Should", f"{pnl['cashflow_should']:+,.2f}")
        colz.metric("Cash Flow — Corrections", f"{pnl['cashflow_corrections']:+,.2f}")
        sign = "Profit" if pnl['pnl_total'] >= 0 else "Loss"
        colw.metric(f"Estimated {sign}", f"{pnl['pnl_total']:+,.2f}")

        if pnl["pnl_is_partial"] == 1:
            st.warning("P&L is **partial** because at least one corrective leg is missing a price (0). Enter a corrective price to finalize P&L.")

        st.download_button(
            label="Download summary (CSV)",
            data=df_summary.to_csv(index=False),
            file_name="instrument_summary.csv",
            mime="text/csv",
        )

    except Exception as e:
        st.error(f"Error computing P&L: {e}")

st.divider()
st.markdown(
"""
**How calculation works**

- Units are signed by side: **Buy = +units**, **Sell = −units**.
- Cash flow convention: **Buy ⇒ negative** (cash outflow), **Sell ⇒ positive** (cash inflow).
- The app proposes corrective units: `Delta Units = Should − Happened`.  
  If > 0 you need to **Buy**; if < 0 you need to **Sell**.
- Final Estimated Profit/Loss is:  
  **(Cashflow Happened + Cashflow Corrections) − Cashflow Should**.  
  Positive means a net **profit** vs the ideal scenario; negative means a **loss**.
- If units already match but prices differ, the **Price-Only Cash Adjustment Needed** column indicates the cash settlement required to align to the ideal price.
"""
)
