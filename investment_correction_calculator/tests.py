
# tests.py
# Minimal smoke tests for engine logic

from decimal import Decimal
from engine import Leg, normalize_table, propose_corrections, compute_pnl, summarize_by_instrument

def make_leg(side, inst, date, units, price):
    units = Decimal(str(units))
    price = Decimal(str(price))
    return Leg(side=side, instrument=inst, date=date, units=units, price=price, value=(units*price))

def test_price_only_adjustment():
    # Same units/side/instrument, different price
    h = [make_leg("Buy","ABC","2025-01-02",100,10.00)]
    s = [make_leg("Buy","ABC","2025-01-02",100,9.50)]
    c = []  # no units correction
    pnl = compute_pnl(h, s, c)
    assert pnl["pnl_total"] == Decimal("-50.00")  # paid 50 more than ideal
    summary = summarize_by_instrument(h, s, c)
    assert summary[0]["Price-Only Cash Adjustment Needed"] == Decimal("50.00")

def test_units_difference_buy():
    # Happened: Buy 80 @ 10; Should: Buy 100 @ 10 → need to Buy 20 (at correction price 12)
    h = [make_leg("Buy","ABC","2025-01-02",80,10.00)]
    s = [make_leg("Buy","ABC","2025-01-02",100,10.00)]
    corr = [make_leg("Buy","ABC","2025-02-01",20,12.00)]
    pnl = compute_pnl(h,s,corr)
    # Happened CF = -800; Corr CF = -240; Should CF = -1000 -> pnl = (-800-240)-(-1000) = -40
    assert pnl["pnl_total"] == Decimal("-40.00")

def test_units_difference_sell():
    # Happened: Buy 120 @ 10; Should: Buy 100 @ 10 → need to Sell 20 (at correction price 9)
    h = [make_leg("Buy","ABC","2025-01-02",120,10.00)]
    s = [make_leg("Buy","ABC","2025-01-02",100,10.00)]
    corr = [make_leg("Sell","ABC","2025-02-01",20,9.00)]
    pnl = compute_pnl(h,s,corr)
    # Happened CF = -1200; Corr CF = +180; Should CF = -1000 -> pnl = (-1200+180)-(-1000) = -20
    assert pnl["pnl_total"] == Decimal("-20.00")

if __name__ == "__main__":
    test_price_only_adjustment()
    test_units_difference_buy()
    test_units_difference_sell()
    print("All tests passed.")
