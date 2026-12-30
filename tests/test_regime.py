"""Plain-Python (no pytest) check for the volatility regime. No network."""
from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import regime as rg  # noqa: E402
from lib.formatter import format_regime, format_watchlist  # noqa: E402

CLASSIFY_CASES = [
    # vix, gex, expected
    (15.0, 4e9, rg.CALM),
    (19.99, 0.0, rg.CALM),
    (15.0, -1e9, rg.WATCH),
    (20.0, 4e9, rg.WATCH),
    (29.99, 4e9, rg.WATCH),
    (20.0, -1.0, rg.HIGH),
    (30.0, 4e9, rg.HIGH),
    (45.0, -5e9, rg.HIGH),
    # GEX missing: VIX decides alone
    (15.0, None, rg.CALM),
    (25.0, None, rg.WATCH),
    (30.0, None, rg.HIGH),
    # VIX missing: no verdict
    (None, -1e9, None),
]

VIX_ROW = {"symbol": "^VIX", "price": 27.3, "prev_close": 18.0}
GEX_ROWS = [(date(2026, 12, 28), 4.6e9), (date(2026, 12, 29), -1.2e9)]


def _csv(last_day: date) -> str:
    prev = last_day - timedelta(days=1)
    return f"date,price,dix,gex\n{prev},7418.97,0.44,4660289415.2\nbad,row\n{last_day},7393.4,0.43,-1200000000.0\n"


def _fetch_with(text: str) -> list:
    resp = mock.Mock(text=text)
    with mock.patch.object(rg.requests, "get", return_value=resp):
        return rg.fetch_gex()


def main() -> int:
    failures = 0

    def check(name: str, got, want) -> None:
        nonlocal failures
        ok = got == want
        failures += not ok
        print(f"{'✓' if ok else '✗'} {name}" + ("" if ok else f": got {got!r}, want {want!r}"))

    for vix, gex, want in CLASSIFY_CASES:
        check(f"classify vix={vix} gex={gex}", rg.classify(vix, gex), want)

    today = datetime.now(timezone.utc).date()
    check("fetch: fresh file, bad row skipped", [g for _, g in _fetch_with(_csv(today))], [4660289415.2, -1.2e9])
    check("fetch: stale file ignored", _fetch_with(_csv(today - timedelta(days=8))), [])
    check("fetch: empty body", _fetch_with(""), [])
    check("fetch: HTML instead of CSV", _fetch_with("<html>\n<body>oops</body>"), [])
    with mock.patch.object(rg.requests, "get", side_effect=rg.requests.ConnectionError):
        check("fetch: network error", rg.fetch_gex(), [])

    high = rg.build_regime(VIX_ROW, GEX_ROWS)
    check("build: level and previous level", (high["level"], high["prev_level"]), (rg.HIGH, rg.CALM))
    lines = format_regime(high)
    check("format: change is shown", lines[0], "🔴 高波動｜大盤波動（前一日 🟢 平靜）")
    check("format: values", lines[1], "VIX 27.3  GEX -12 億（12/29）")

    failed = rg.build_regime({"symbol": "^VIX", "error": "http 500"}, [])
    check("format: all sources down", format_regime(failed), ["⚪ 大盤波動：抓不到 VIX，今天無法判斷", "VIX n/a  GEX n/a"])

    rows = [{"symbol": "NVDA", "price": 100.0, "change_pct": 1.0}]
    check("watchlist: regime on top", format_watchlist(rows, high).startswith("🔴"), True)
    check("watchlist: unchanged without regime", format_watchlist(rows).startswith("📊"), True)

    print(f"\n{failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
