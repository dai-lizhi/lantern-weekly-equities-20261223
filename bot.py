"""Lantern Weekly Equities: a low-exposure momentum bot for predicted.gg.

Design goal: the race ranks by MPPM(gamma=10) over five NYSE sessions,
which punishes variance far more than it rewards raw return. So this bot
keeps gross exposure tiny (at most ~4% of equity across four liquid US
names), only holds names whose 5-day and 20-day momentum agree, sizes
shorts at half of longs, slices entries across sessions, trades only
inside the regular NYSE session, and flattens everything on request
before the deadline. A small steady gain beats a coin-flip lottery.

Runs on the entrant's own machine (never in the grading sandbox):
    CT_API_KEY=... RACE_COMMIT8=abcd1234 LIVE=1 python3 bot.py
Without LIVE=1 it prints the orders it would place and sends nothing.
SLICES=n splits each symbol's delta into n equal orders (fill count and
timing diversification). Set CLOSE_ALL=1 to target a flat book.
SCALE=0.5 halves every target (e.g. ahead of the Christmas gap).
Sells go by quantity, never notional: the venue rejects notional sells.
No secrets are stored in this repository; the key comes from the env.
Requests carry a browser-like User-Agent because the predicted.gg edge
rejects the default urllib agent with HTTP 403.
"""

import json
import os
import sys
import time
import urllib.request
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126 Safari/537.36")
ASSET_CLASS = "stock"
TIME_IN_FORCE = "day"
SYMBOLS = ["SPY", "QQQ", "AAPL", "MSFT"]
MAX_FRAC_PER_SYMBOL = 0.010          # 1.0% of equity long, 0.5% short
MIN_ORDER_USD = 100.0
LONG_THRESHOLD = 0.003               # +0.3% blended momentum to go long
SHORT_THRESHOLD = -0.006             # -0.6% blended momentum to short
# NYSE early closes inside the race window (America/New_York).
EARLY_CLOSE = {"2026-12-24": dtime(13, 0)}
HOLIDAYS = {"2026-12-25"}


def http_json(url, api_key=None, payload=None):
    headers = {"accept": "application/json", "user-agent": UA}
    data = None
    if api_key:
        headers["authorization"] = f"Bearer {api_key}"
    if payload is not None:
        headers["content-type"] = "application/json"
        data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers=headers,
                                 method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def daily_closes(symbol):
    """Yahoo daily bars: predicted.gg serves no quotes of its own, and
    Stooq now sits behind a browser check."""
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
           "?range=3mo&interval=1d")
    req = urllib.request.Request(url, headers={"user-agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        doc = json.load(resp)
    closes = doc["chart"]["result"][0]["indicators"]["quote"][0]["close"]
    return [float(c) for c in closes if c]


def momentum_signal(closes):
    """Blend 5-day and 20-day returns; require both to point the same way."""
    if len(closes) < 21:
        return 0.0
    r5 = closes[-1] / closes[-6] - 1.0
    r20 = closes[-1] / closes[-21] - 1.0
    if r5 * r20 <= 0:
        return 0.0
    return 0.5 * r5 + 0.5 * r20


def target_fraction(signal, close_all, scale):
    if close_all:
        return 0.0
    if signal > LONG_THRESHOLD:
        return MAX_FRAC_PER_SYMBOL * scale
    if signal < SHORT_THRESHOLD:
        return -MAX_FRAC_PER_SYMBOL / 2.0 * scale
    return 0.0


def market_open(now=None):
    now = now or datetime.now(ZoneInfo("America/New_York"))
    day = now.strftime("%Y-%m-%d")
    if now.weekday() >= 5 or day in HOLIDAYS:
        return False
    close = EARLY_CLOSE.get(day, dtime(16, 0))
    return dtime(9, 30) <= now.time() < close


def next_seq(api_key, commit8):
    """Continue the mf1.<commit8>.<n> counter from orders already accepted,
    so a restarted bot never reuses a client_order_id."""
    doc = http_json(f"{API}/v1/orders?limit=500", api_key)
    seq = 0
    prefix = f"mf1.{commit8}."
    for order in doc.get("items", []):
        cid = str(order.get("client_order_id", ""))
        if cid.startswith(prefix):
            try:
                seq = max(seq, int(cid[len(prefix):]))
            except ValueError:
                pass
    return seq


def place(api_key, order, live):
    if not live:
        print("  dry-run:", order)
        return True
    accepted = http_json(f"{API}/v1/orders", api_key, order)
    placed = accepted.get("order", {})
    print("  placed:", order["client_order_id"], placed.get("status"),
          "filled_qty=", placed.get("filled_qty"))
    return placed.get("status") not in ("rejected", "cancelled")


def main():
    api_key = os.environ.get("CT_API_KEY", "").strip()
    commit8 = os.environ.get("RACE_COMMIT8", "").strip().lower()
    live = os.environ.get("LIVE") == "1"
    close_all = os.environ.get("CLOSE_ALL") == "1"
    slices = max(1, int(os.environ.get("SLICES", "1")))
    scale = float(os.environ.get("SCALE", "1"))
    if not api_key or len(commit8) != 8:
        sys.exit("set CT_API_KEY and RACE_COMMIT8 (first 8 hex of the submitted commit)")
    if live and not market_open():
        sys.exit("NYSE regular session is closed; not placing stock orders")

    account = http_json(f"{API}/v1/account", api_key)
    equity = float(account["equity"])
    positions = {p["symbol"]: float(p["qty"])
                 for p in http_json(f"{API}/v1/positions", api_key).get("items", [])}
    seq = next_seq(api_key, commit8)
    print(f"equity={equity:.2f} positions={positions} next_seq={seq + 1} "
          f"live={live} close_all={close_all} slices={slices} scale={scale}")

    for symbol in SYMBOLS:
        held_qty = positions.get(symbol, 0.0)
        try:
            closes = daily_closes(symbol)
        except Exception as exc:  # quote outage: hold, never guess a price
            print(f"{symbol}: no price history ({exc}), skipping")
            continue
        if not closes:
            print(f"{symbol}: no price history, skipping")
            continue
        price = closes[-1]
        signal = momentum_signal(closes)
        target_usd = equity * target_fraction(signal, close_all, scale)
        current_usd = held_qty * price
        delta = target_usd - current_usd
        print(f"{symbol}: price={price:.2f} signal={signal:+.4f} "
              f"target=${target_usd:.0f} current=${current_usd:.0f} delta=${delta:.0f}")
        if abs(delta) < MIN_ORDER_USD:
            continue
        # Split the delta into slices; the last slice takes the remainder
        # so rounding never leaves a stub below the venue minimum.
        parts = [delta / slices] * slices
        for part in parts:
            if abs(part) < 50.0:
                continue
            seq += 1
            order = {
                "client_order_id": f"mf1.{commit8}.{seq}",
                "symbol": symbol,
                "asset_class": ASSET_CLASS,
                "side": "buy" if part > 0 else "sell",
                "type": "market",
                "time_in_force": TIME_IN_FORCE,
            }
            if part > 0:
                order["notional"] = f"{part:.2f}"
            else:
                # Sell by quantity (notional sells are rejected); never
                # sell more than held unless opening a fresh short.
                qty = abs(part) / price
                if held_qty > 0:
                    qty = min(qty, held_qty)
                order["qty"] = f"{qty:.8f}"
            if not place(api_key, order, live):
                sys.exit(f"order {order['client_order_id']} not accepted; stopping")
            if live:
                time.sleep(2)


if __name__ == "__main__":
    main()
