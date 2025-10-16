
# engine.py
# Core calculation engine for the "Investment Transaction Correction Calculator".
# No external web access or price fetching is performed: all prices/dates must be supplied by the user.
# Author: ChatGPT (GPT-5 Pro)

from __future__ import annotations
from dataclasses import dataclass, asdict
from decimal import Decimal, getcontext, ROUND_HALF_UP
from typing import List, Dict, Tuple, Optional
from datetime import datetime
import math

getcontext().prec = 28  # plenty for money + units math

MONEY_Q = Decimal("0.01")
UNITS_Q = Decimal("0.0001")

# --- Data model ----------------------------------------------------------------

@dataclass
class Leg:
    """One trade leg: buy/sell of an instrument."""
    side: str                   # 'Buy' or 'Sell'
    instrument: str             # instrument / security name
    date: str                   # date string as provided by user (no parsing enforced)
    units: Decimal              # positive quantity
    price: Decimal              # price per unit (>=0)
    value: Decimal              # absolute value = units * price (>=0)

    def signed_units(self) -> Decimal:
        """+units for Buy, -units for Sell"""
        s = (self.side or "").strip().lower()
        if s.startswith("b"):
            return self.units
        elif s.startswith("s"):
            return -self.units
        else:
            raise ValueError(f"Invalid side: {self.side} (must be 'Buy' or 'Sell')")

    def cash_flow(self) -> Decimal:
        """
        Signed cash flow.
        Convention: Buy => cash outflow (negative), Sell => inflow (positive).
        cash_flow = - signed_units * price
        """
        return -(self.signed_units() * self.price)

    @staticmethod
    def from_row(row: dict) -> "Leg":
        """
        Accepts typical fields (case-insensitive):
        'Bought/Sold','Instrument Name','Date','Units','Price','Value'
        Computes the missing field among Price/Value if possible.
        """
        def to_decimal(x) -> Decimal:
            if x is None or (isinstance(x, str) and x.strip() == ""):
                return None
            return Decimal(str(x))

        side = (row.get("Bought/Sold") or row.get("side") or "").strip().title()
        instrument = str(row.get("Instrument Name") or row.get("instrument") or "").strip()
        date = str(row.get("Date") or row.get("date") or "").strip()

        units = to_decimal(row.get("Units"))
        price = to_decimal(row.get("Price"))
        value = to_decimal(row.get("Value"))

        if units is None:
            raise ValueError("Units is required.")
        if units < 0:
            # we only store positive units; the sign is encoded by side
            units = -units
            # if units negative, flip side for clarity
            side = "Sell" if side.lower().startswith("b") else "Buy"

        # compute missing price/value if possible
        if price is None and value is None:
            raise ValueError("Provide at least Price or Value (one can be computed from the other).")

        if price is None and value is not None:
            if units == 0:
                price = Decimal("0")
            else:
                price = (value / units)
        if value is None and price is not None:
            value = (units * price)

        # normalize rounding (display rounding is handled in UI, but keep good precision here)
        units = units.quantize(UNITS_Q)
        price = price.quantize(UNITS_Q)
        value = value.quantize(MONEY_Q)

        return Leg(side=side, instrument=instrument, date=date, units=units, price=price, value=value)


# --- Aggregation helpers --------------------------------------------------------

def normalize_table(raw_rows: List[dict]) -> List[Leg]:
    """Turn a list of dict rows into Leg objects; filters out empty rows."""
    legs: List[Leg] = []
    for r in raw_rows:
        # skip rows that are completely empty
        if all(v in (None, "", 0) for v in r.values()):
            continue
        legs.append(Leg.from_row(r))
    return legs

def by_instrument(legs: List[Leg]) -> Dict[str, List[Leg]]:
    d: Dict[str, List[Leg]] = {}
    for leg in legs:
        key = (leg.instrument or "").strip().lower()
        d.setdefault(key, []).append(leg)
    return d

def sum_cash_flow(legs: List[Leg]) -> Decimal:
    return sum((l.cash_flow() for l in legs), Decimal("0"))

def sum_signed_units(legs: List[Leg]) -> Decimal:
    return sum((l.signed_units() for l in legs), Decimal("0"))

def sum_abs_value(legs: List[Leg]) -> Decimal:
    return sum((l.value for l in legs), Decimal("0"))

def weighted_avg_price(legs: List[Leg]) -> Optional[Decimal]:
    """
    Compute a meaningful average price for a *set of legs with the same side*.
    If the set mixes buys and sells, this function returns None.
    """
    if not legs:
        return None
    signs = set("Buy" if l.signed_units() > 0 else "Sell" for l in legs if l.units > 0)
    if len(signs) != 1:
        return None
    total_units = sum((l.units for l in legs), Decimal("0"))
    if total_units == 0:
        return None
    total_val = sum((l.units * l.price for l in legs), Decimal("0"))
    return (total_val / total_units).quantize(UNITS_Q, rounding=ROUND_HALF_UP)


# --- Core logic ----------------------------------------------------------------

def propose_corrections(happened: List[Leg], should: List[Leg]) -> List[Leg]:
    """
    For every instrument present in either happened/should, compute delta units:
        delta = net_units_should - net_units_happened
    If delta > 0 => need to BUY delta units to fix.
    If delta < 0 => need to SELL |delta| units to fix.
    Price and Date for corrective legs are left at 0/blank to be filled by the user.
    """
    result: List[Leg] = []
    h_by = by_instrument(happened)
    s_by = by_instrument(should)

    instruments = set(list(h_by.keys()) + list(s_by.keys()))
    for inst in sorted(instruments):
        h_units = sum_signed_units(h_by.get(inst, []))
        s_units = sum_signed_units(s_by.get(inst, []))
        delta = (s_units - h_units).quantize(UNITS_Q)

        if delta == 0:
            continue

        side = "Buy" if delta > 0 else "Sell"
        units = abs(delta)
        # price=0 as placeholder (user must enter corrective execution price for the correction date)
        leg = Leg(
            side=side,
            instrument=s_by.get(inst, h_by.get(inst, []))[0].instrument if s_by.get(inst) else h_by[inst][0].instrument,
            date="",  # allow user to set correction date
            units=units,
            price=Decimal("0"),
            value=(units * Decimal("0")).quantize(MONEY_Q)
        )
        result.append(leg)
    return result

def compute_pnl(happened: List[Leg], should: List[Leg], corrections: List[Leg]) -> Dict[str, Decimal]:
    """
    Final estimated P&L given:
      - what happened (executed legs),
      - what should have happened (ideal legs at the intended date/price),
      - corrective actions (buy/sell units on the correction date at correction prices).
    P&L is computed as:
        PnL_total = (CF_happened + CF_corrections) - CF_should
    where CF_x are signed cash flows (Buy negative, Sell positive).
    Positive P&L => net gain vs the ideal scenario; Negative => loss vs ideal.
    """
    cf_h = sum_cash_flow(happened)
    cf_s = sum_cash_flow(should)

    # Ensure correction legs have prices; if any price is zero, treat as missing and exclude from CF,
    # while reporting that P&L is partial.
    missing_price = False
    cf_c = Decimal("0")
    for c in corrections:
        if c.price is None or c.price == 0:
            missing_price = True
            continue
        cf_c += c.cash_flow()

    pnl = (cf_h + cf_c) - cf_s
    return {
        "cashflow_happened": cf_h.quantize(MONEY_Q, rounding=ROUND_HALF_UP),
        "cashflow_should": cf_s.quantize(MONEY_Q, rounding=ROUND_HALF_UP),
        "cashflow_corrections": cf_c.quantize(MONEY_Q, rounding=ROUND_HALF_UP),
        "pnl_total": pnl.quantize(MONEY_Q, rounding=ROUND_HALF_UP),
        "pnl_is_partial": Decimal(1 if missing_price else 0)
    }

def summarize_by_instrument(happened: List[Leg], should: List[Leg], corrections: List[Leg]):
    """
    Build a by-instrument summary including deltas and suggested action.
    Returns a list of dictionaries suitable for tabular display.
    """
    rows = []
    h_by = by_instrument(happened)
    s_by = by_instrument(should)
    c_by = by_instrument(corrections)

    instruments = sorted(set(list(h_by.keys()) + list(s_by.keys()) + list(c_by.keys())))

    for inst in instruments:
        h_legs = h_by.get(inst, [])
        s_legs = s_by.get(inst, [])
        c_legs = c_by.get(inst, [])

        h_units = sum_signed_units(h_legs)
        s_units = sum_signed_units(s_legs)
        delta_units = (s_units - h_units).quantize(UNITS_Q)

        # Determine recommended corrective side
        action = ""
        corr_units = Decimal("0")
        corr_price = Decimal("0")
        corr_value = Decimal("0")

        if delta_units != 0:
            action = "Buy" if delta_units > 0 else "Sell"
            corr_units = abs(delta_units)
            if c_legs:
                # assume single correction leg per instrument for display (streamlit UI supports multi, but common case is one)
                corr_price = max((l.price for l in c_legs), default=Decimal("0"))
                corr_value = (corr_units * corr_price).quantize(MONEY_Q)
        else:
            action = "None (units aligned)"

        row = {
            "Instrument": h_legs[0].instrument if h_legs else (s_legs[0].instrument if s_legs else ""),
            "Net Units - Happened": h_units,
            "Net Units - Should": s_units,
            "Delta Units (Should - Happened)": delta_units,
            "Recommended Action": action,
            "Correction Units": corr_units,
            "Correction Price": corr_price,
            "Correction Value": corr_value,
            "CF Happened": sum_cash_flow(h_legs).quantize(MONEY_Q),
            "CF Should": sum_cash_flow(s_legs).quantize(MONEY_Q),
            "CF Corrections": sum_cash_flow(c_legs).quantize(MONEY_Q) if all(l.price != 0 for l in c_legs) else Decimal("0.00"),
            "Price-Only Cash Adjustment Needed": (sum_cash_flow(s_legs) - sum_cash_flow(h_legs)).quantize(MONEY_Q) if delta_units == 0 else Decimal("0.00")
        }
        rows.append(row)

    return rows

# Convenience helpers for CLI/UI -------------------------------------------------

def legs_to_rows(legs: List[Leg]) -> List[dict]:
    return [asdict(l) for l in legs]

def rows_to_legs(rows: List[dict]) -> List[Leg]:
    return normalize_table(rows)
