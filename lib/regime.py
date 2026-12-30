"""Market volatility regime from VIX + dealer gamma exposure (GEX).

This answers "how big will the moves be?", NOT "which way will it go?".
Backtest on the S&P 500, 2018-01 to 2026-12, using the previous day's GEX
(what we actually have at 06:00 Taipei):

    level    share of days   next-day |move| >= 2%   next-day volatility
    calm         63%                 1.6%                  12%
    watch        24%                 9.2%                  20%
    high         13%                27.7%                  38%

Next-day direction is close to a coin flip in every level (53-56% up), so a
"high" reading means "size down", not "sell".
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Tuple

import requests

VIX_SYMBOL = "^VIX"
# Daily file with columns date,price,dix,gex. It is refreshed around 18:00 New
# York time, i.e. after our 22:00 UTC cron in winter, so GEX is often one
# trading day old.
GEX_URL = "https://squeezemetrics.com/monitor/static/DIX.csv"
# If the file stops updating, ignore it rather than trust old numbers.
GEX_MAX_AGE_DAYS = 7

VIX_WATCH = 20.0
VIX_HIGH = 30.0

CALM, WATCH, HIGH = "calm", "watch", "high"


def classify(vix: Optional[float], gex: Optional[float]) -> Optional[str]:
    """Return the level, or None without VIX. A missing GEX means VIX only."""
    if vix is None:
        return None
    negative_gex = gex is not None and gex < 0
    if vix >= VIX_HIGH or (vix >= VIX_WATCH and negative_gex):
        return HIGH
    if vix >= VIX_WATCH or negative_gex:
        return WATCH
    return CALM


def parse_gex(csv_text: str) -> List[Tuple[date, float]]:
    """Parse the last few (date, gex) rows, oldest first. Skips bad rows."""
    lines = csv_text.strip().splitlines()
    if not lines:
        return []
    header = [h.strip().lower() for h in lines[0].split(",")]
    i_date, i_gex = header.index("date"), header.index("gex")
    out: List[Tuple[date, float]] = []
    for line in lines[1:][-5:]:
        cols = line.split(",")
        try:
            out.append((date.fromisoformat(cols[i_date].strip()), float(cols[i_gex])))
        except (ValueError, IndexError):
            continue
    return out


def fetch_gex(timeout: float = 8.0) -> List[Tuple[date, float]]:
    """Fetch recent GEX rows. Returns [] on any failure or if data is stale."""
    try:
        r = requests.get(GEX_URL, timeout=timeout)
        r.raise_for_status()
        rows = parse_gex(r.text)
    except (requests.RequestException, ValueError):
        return []
    if not rows:
        return []
    age = (datetime.now(timezone.utc).date() - rows[-1][0]).days
    return rows if age <= GEX_MAX_AGE_DAYS else []


def build_regime(vix_row: Dict, gex_rows: List[Tuple[date, float]]) -> Dict:
    """Combine a stock.py row for ^VIX with GEX rows into one dict."""
    vix = vix_row.get("price")
    gex = gex_rows[-1][1] if gex_rows else None
    prev_gex = gex_rows[-2][1] if len(gex_rows) >= 2 else None
    return {
        "level": classify(vix, gex),
        "prev_level": classify(vix_row.get("prev_close"), prev_gex),
        "vix": vix,
        "gex": gex,
        "gex_date": gex_rows[-1][0] if gex_rows else None,
    }
