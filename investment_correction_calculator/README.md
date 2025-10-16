
# Investment Transaction Correction Calculator

A Python app (Streamlit + engine module + optional CLI) to calculate the corrective action and the **final estimated profit or loss** when an investment transaction has been processed incorrectly.

## What it does

- Collects three sets of inputs with exactly these headings:

  - **What has happened**
  - **What should have happened**
  - **Corrective Action**

  Each with columns: `Bought/Sold`, `Instrument Name`, `Date`, `Units`, `Price`, `Value`.

- Derives the **Corrective Action** automatically **from the difference in units** (`Should − Happened`).  
  If the difference is positive ➜ **Buy** that many units. If negative ➜ **Sell** that many units.
  You supply the **Date** and **Price** for the corrective trades.

- Computes the **final estimated Profit/Loss** as:

  ```
  (Cashflow Happened + Cashflow Corrections) − Cashflow Should
  ```

  where **Buy = cash outflow (−)** and **Sell = cash inflow (+)**.

- If units already match but prices differ, the app shows the **Price‑Only Cash Adjustment Needed**.

> **Note:** No external market data is fetched. You provide all dates/prices.

---

## Quick start (Streamlit UI)

1. Ensure Python 3.9+ is installed.
2. Install dependencies:

   ```bash
   pip install streamlit pandas
   ```

3. Run the app:

   ```bash
   streamlit run app.py
   ```

4. In the UI:
   - Fill **What has happened** and **What should have happened**.
   - Click **Auto‑generate corrective legs**.
   - Enter **Date** and **Price** for the corrective rows.
   - Click **Compute Estimated Profit / Loss**.

---

## Command line (optional)

Prepare CSV files with columns: `Bought/Sold,Instrument Name,Date,Units,Price,Value`

```bash
python cli.py --happened happened.csv --should should.csv --corrections corrections.csv
```

If you omit `--corrections`, the tool will propose corrections from unit differences (with price=0.0, so P&L will be partial until you provide prices).

---

## Calculation details

- **Sign conventions**
  - Position change: Buy = +units, Sell = −units.
  - Cash flow: Buy = negative, Sell = positive.
- **Unit difference:** for each instrument, `Delta Units = Net Units(Should) − Net Units(Happened)`
- **Corrective logic:**
  - If `Delta Units > 0` ➜ **Buy** `Delta Units`.
  - If `Delta Units < 0` ➜ **Sell** `|Delta Units|`.
- **Final P/L:** `(CF_Happened + CF_Corrections) − CF_Should`
- **Price-only mispricing:** When `Delta Units = 0` but prices differ, the calculator displays the cash settlement required.

All arithmetic is performed with Python `Decimal` for money‑safe precision. Values are rounded to 2 decimals for money and 7 for units when displayed.

---

## Files

- `engine.py` – core calculation logic and data model
- `app.py` – Streamlit user interface
- `cli.py` – optional command line tool
- `tests.py` – minimal smoke tests
- `README.md` – this document

---

## Examples

### Example 1 — Units shortfall
- Happened: Buy 80 @ 10.00
- Should:   Buy 100 @ 10.00
- Corrective: **Buy 20** @ 12.00

Cash flows:
- Happened = −800.00
- Corrections = −240.00
- Should = −1000.00

**Estimated P/L** = (−800 − 240) − (−1000) = **−40.00** → Loss

### Example 2 — Units excess
- Happened: Buy 120 @ 10.00
- Should:   Buy 100 @ 10.00
- Corrective: **Sell 20** @ 9.00

**Estimated P/L** = (−1200 + 180) − (−1000) = **−20.00** → Loss

### Example 3 — Price-only error (no unit difference)
- Happened: Buy 100 @ 10.00
- Should:   Buy 100 @ 9.50

Units match; correction **units** not required.  
**Price‑Only Cash Adjustment Needed**: 50.00 (to be settled in cash).  
**Estimated P/L** = −50.00

---

## Notes & assumptions

- Fees/commissions/slippage are not modeled; add separate legs if you wish to include them.
- Multiple legs per section are supported; the app aggregates by instrument.
- If instruments differ between sections, the app will propose per‑instrument corrections (reverse wrong units and/or add missing ones).
- The app does not fetch live prices. Enter the corrective date price yourself.
