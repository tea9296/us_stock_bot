"""Render watchlist rows into the LINE-friendly text we send to the user."""
from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo

from .regime import CALM, HIGH, WATCH

_TZ = ZoneInfo("Asia/Taipei")


def _emoji(change_pct: Optional[float]) -> str:
    if change_pct is None:
        return "⚪"
    if change_pct >= 0.05:
        return "🟢"
    if change_pct <= -0.05:
        return "🔴"
    return "⚪"


def _fmt_price(p: Optional[float]) -> str:
    if p is None:
        return "N/A"
    if p >= 1000:
        return f"${p:,.2f}"
    return f"${p:.2f}"


def _fmt_pct(p: Optional[float]) -> str:
    if p is None:
        return "n/a"
    sign = "+" if p >= 0 else ""
    return f"{sign}{p:.2f}%"


def _render_rows(rows: List[Dict]) -> List[str]:
    """Shared row-rendering logic for watchlist and query views."""
    lines: List[str] = []
    for row in rows:
        sym = row.get("symbol", "?")
        if row.get("error"):
            lines.append(f"{sym}  ⚠️ {row['error']}")
            continue

        emoji = _emoji(row.get("change_pct"))
        lines.append(
            f"{sym}  {_fmt_price(row.get('price'))}  "
            f"{_fmt_pct(row.get('change_pct'))} {emoji}"
        )

        # Post-market first (more recent than regular close).
        if row.get("post_price") is not None:
            lines.append(
                f"  盤後 {_fmt_price(row['post_price'])} "
                f"({_fmt_pct(row.get('post_change_pct'))})"
            )
        if row.get("pre_price") is not None:
            lines.append(
                f"  盤前 {_fmt_price(row['pre_price'])} "
                f"({_fmt_pct(row.get('pre_change_pct'))})"
            )
    return lines


_LEVEL_LABEL = {CALM: "🟢 平靜", WATCH: "🟡 留意", HIGH: "🔴 高波動"}

# Odds and sizes come from the backtest in regime.py. Size is the calm-day
# volatility divided by that level's volatility, i.e. equal risk per position.
_LEVEL_ADVICE = {
    CALM: ["S&P 500 隔天漲跌逾 2% 機率約 2%，部位照常"],
    WATCH: [
        "S&P 500 隔天漲跌逾 2% 機率約 9%",
        "👉 新部位約平常的 6 成，停損放寬",
    ],
    HIGH: [
        "S&P 500 隔天漲跌逾 2% 機率約 27%，漲跌都可能",
        "👉 新部位約平常的 3 成，避免槓桿",
        "這不是賣出訊號",
    ],
}


def format_regime(regime: Dict) -> List[str]:
    """Render the volatility regime block shown above the daily watchlist."""
    level = regime.get("level")
    prev = regime.get("prev_level")
    vix, gex, gex_date = regime.get("vix"), regime.get("gex"), regime.get("gex_date")

    if level is None:
        head = "⚪ 大盤波動：抓不到 VIX，今天無法判斷"
    else:
        head = f"{_LEVEL_LABEL[level]}｜大盤波動"
        if prev is not None and prev != level:
            head += f"（前一日 {_LEVEL_LABEL[prev]}）"

    parts = [f"VIX {vix:.1f}" if vix is not None else "VIX n/a"]
    if gex is not None and gex_date is not None:
        parts.append(f"GEX {gex / 1e8:+.0f} 億（{gex_date.month}/{gex_date.day}）")
    else:
        parts.append("GEX n/a")
    return [head, "  ".join(parts), *_LEVEL_ADVICE.get(level, [])]


def format_watchlist(rows: List[Dict], regime: Optional[Dict] = None) -> str:
    today = datetime.now(_TZ).strftime("%Y/%m/%d %a")
    lines: List[str] = []
    if regime is not None:
        # On top, so it survives truncation and shows in the notification.
        lines.extend(format_regime(regime))
        lines.append("")
    lines.extend([f"📊 {today} 美股清單", ""])
    lines.extend(_render_rows(rows))
    lines.append("")
    lines.append("─────────────")
    lines.append("加 SYMBOL  /  刪 SYMBOL  /  list  /  help")
    return "\n".join(lines)


def format_query(rows: List[Dict]) -> str:
    """Render a one-off price query (not from the watchlist)."""
    now = datetime.now(_TZ).strftime("%Y/%m/%d %H:%M")
    lines = [f"🔍 股價查詢  ({now})", ""]
    lines.extend(_render_rows(rows))
    return "\n".join(lines)


def format_empty() -> str:
    return (
        "📋 watchlist 目前是空的。\n\n"
        "用「加 NVDA」加入股票，或一次加多檔：「加 NVDA TSM AAPL」"
    )


HELP_TEXT = (
    "📖 使用說明\n\n"
    "加 NVDA              加入一檔\n"
    "加 NVDA TSM AAPL     一次加多檔\n"
    "刪 NVDA              移除\n"
    "查 NVDA              即時查價\n"
    "查 NVDA TSM          一次查多檔\n"
    "list / 清單          看目前清單 + 現價\n"
    "help                 這個說明\n\n"
    "每天台灣時間 7:30 左右會自動推當天清單。"
)
