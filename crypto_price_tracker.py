#!/usr/bin/env python3
import argparse
import csv
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import requests

APP_NAME = "crypto_tracker"
HOME_DIR = Path(os.path.expanduser(f"~/.{APP_NAME}"))
DEFAULT_LOG = HOME_DIR / "prices.csv"

# Minimal symbol -> CoinGecko id map (extendable)
COIN_MAP = {
    "btc": "bitcoin",
    "eth": "ethereum",
    "sol": "solana",
    "xrp": "ripple",
    "ada": "cardano",
    "doge": "dogecoin",
    "bnb": "binancecoin",
    "ltc": "litecoin",
    "avax": "avalanche-2",
    "matic": "matic-network",
}

SUPPORTED_VS = {"usd", "eur", "gbp", "inr", "jpy", "aud", "cad"}

def ensure_dirs(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)

def now_iso():
    return datetime.now(timezone.utc).isoformat()

def parse_coin_list(coins_str: str) -> List[str]:
    coins = [c.strip().lower() for c in coins_str.split(",") if c.strip()]
    return coins or ["btc", "eth"]

def to_ids(symbols: List[str]) -> Tuple[List[str], Dict[str, str]]:
    missing = [s for s in symbols if s not in COIN_MAP]
    if missing:
        raise ValueError(
            f"Unknown coin symbol(s): {', '.join(missing)}. "
            f"Known: {', '.join(sorted(COIN_MAP.keys()))}"
        )
    id_map = {s: COIN_MAP[s] for s in symbols}
    return list(id_map.values()), id_map

def fetch_prices(coin_ids: List[str], vs: str) -> Dict[str, float]:
    url = "https://api.coingecko.com/api/v3/simple/price"
    params = {
        "ids": ",".join(coin_ids),
        "vs_currencies": vs.lower(),
    }
    headers = {"User-Agent": "crypto-price-tracker/1.0"}
    r = requests.get(url, params=params, headers=headers, timeout=20)
    r.raise_for_status()
    data = r.json()
    out = {}
    for cid in coin_ids:
        price = data.get(cid, {}).get(vs.lower())
        if price is None:
            continue
        out[cid] = float(price)
    return out

def write_csv(path: Path, rows: List[Dict[str, str]]):
    ensure_dirs(path)
    file_exists = path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["timestamp", "symbol", "vs", "price"])
        if not file_exists:
            w.writeheader()
        for row in rows:
            w.writerow(row)

def load_last_n(path: Path, symbol: str, vs: str, n: int) -> List[float]:
    if not path.exists() or n <= 0:
        return []
    vals = []
    with path.open("r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for rec in r:
            if rec.get("symbol") == symbol and rec.get("vs") == vs:
                try:
                    vals.append(float(rec.get("price", "")))
                except Exception:
                    pass
    return vals[-n:]

def compute_ma(values: List[float]) -> float:
    return sum(values) / len(values) if values else float("nan")

def parse_thresholds(items: List[str]) -> Dict[str, float]:
    # format: "btc:60000"
    out = {}
    for item in items or []:
        if ":" not in item:
            raise ValueError(f"Bad threshold '{item}'. Use like btc:60000")
        sym, num = item.split(":", 1)
        sym = sym.strip().lower()
        out[sym] = float(num)
    return out

def print_prices(prices_by_sym: Dict[str, float], vs: str, ma_map: Dict[str, float] = None):
    vs = vs.upper()
    for sym in sorted(prices_by_sym.keys()):
        p = prices_by_sym[sym]
        ma_str = ""
        if ma_map and sym in ma_map and ma_map[sym] == ma_map[sym]:  # not NaN
            ma_str = f" | MA: {ma_map[sym]:,.2f}"
        print(f"{sym.upper():<5} {p:,.2f} {vs}{ma_str}")

def evaluate_alerts(prices_by_sym: Dict[str, float],
                    above: Dict[str, float],
                    below: Dict[str, float]) -> List[str]:
    alerts = []
    for sym, price in prices_by_sym.items():
        if sym in above and price > above[sym]:
            alerts.append(f"ALERT: {sym.upper()} price {price:,.2f} > {above[sym]:,.2f}")
        if sym in below and price < below[sym]:
            alerts.append(f"ALERT: {sym.upper()} price {price:,.2f} < {below[sym]:,.2f}")
    return alerts

def run_once(symbols: List[str], vs: str, log_path: Path, do_log: bool, ma_n: int,
             alert_above: Dict[str, float], alert_below: Dict[str, float]) -> int:
    coin_ids, id_map = to_ids(symbols)
    raw = fetch_prices(coin_ids, vs)
    # Convert ids -> symbols
    prices_by_sym = {}
    for sym, cid in id_map.items():
        if cid in raw:
            prices_by_sym[sym] = raw[cid]

    # Build MA map if requested
    ma_map = {}
    if ma_n > 0:
        for sym in symbols:
            vals = load_last_n(log_path, sym, vs.lower(), ma_n)
            ma_map[sym] = compute_ma(vals) if vals else float("nan")

    # Print
    print(f"{now_iso()}  vs={vs.upper()}")
    print_prices(prices_by_sym, vs, ma_map)

    # Alerts
    alerts = evaluate_alerts(prices_by_sym, alert_above, alert_below)
    for a in alerts:
        print(a)

    # Log
    if do_log:
        rows = [
            {"timestamp": now_iso(), "symbol": sym, "vs": vs.lower(), "price": f"{price:.8f}"}
            for sym, price in prices_by_sym.items()
        ]
        write_csv(log_path, rows)

    # Exit code: 0 if no alerts, 2 if alerts fired
    return 2 if alerts else 0

def parse_args():
    p = argparse.ArgumentParser(
        description="Track crypto prices (CoinGecko), alerts, and CSV logging."
    )
    p.add_argument("--coins", default="btc,eth",
                   help="Comma-separated symbols (default: btc,eth). Supported: "
                        + ",".join(sorted(COIN_MAP.keys())))
    p.add_argument("--vs", default="usd",
                   help=f"Fiat currency (default: usd). Supported: {','.join(sorted(SUPPORTED_VS))}")
    p.add_argument("--once", action="store_true", help="Run once and exit")
    p.add_argument("--watch", type=int, default=0, metavar="SECONDS",
                   help="Poll every N seconds (>=10 recommended)")
    p.add_argument("--alert-above", action="append", default=[],
                   help="Alert if symbol price goes above value, e.g., --alert-above btc:70000")
    p.add_argument("--alert-below", action="append", default=[],
                   help="Alert if symbol price goes below value, e.g., --alert-below eth:3000")
    p.add_argument("--ma", type=int, default=0, metavar="N",
                   help="Show moving average from last N logged points (per symbol)")
    p.add_argument("--log-path", default=str(DEFAULT_LOG), help="Path to CSV log file")
    p.add_argument("--no-log", action="store_true", help="Disable CSV logging")
    return p.parse_args()

def main():
    args = parse_args()
    vs = args.vs.lower()
    if vs not in SUPPORTED_VS:
        raise SystemExit(f"Unsupported --vs '{vs}'. Choose from {', '.join(sorted(SUPPORTED_VS))}")
    symbols = parse_coin_list(args.coins)

    log_path = Path(args.log_path)
    if not args.no_log:
        ensure_dirs(log_path)

    try:
        above = parse_thresholds(args.alert_above)
        below = parse_thresholds(args.alert_below)
    except ValueError as e:
        raise SystemExit(str(e))

    # Validate alert symbols exist in chosen symbol list
    for group in (above, below):
        for sym in group.keys():
            if sym not in symbols:
                raise SystemExit(f"Alert symbol '{sym}' not in --coins list ({args.coins})")

    if args.once or args.watch <= 0:
        code = run_once(symbols, vs, log_path, not args.no_log, args.ma, above, below)
        raise SystemExit(code)

    # Watch loop
    interval = max(10, args.watch)
    print(f"Watching {','.join(symbols).upper()} every {interval}s in {vs.upper()} (Ctrl+C to stop)")
    try:
        while True:
            code = run_once(symbols, vs, log_path, not args.no_log, args.ma, above, below)
            # Non-zero exit code only used for CI contexts; keep loop running
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nStopped.")

if __name__ == "__main__":
    main()
