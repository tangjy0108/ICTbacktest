"""
ICT quantification helpers — shared across all strategy families.

Jesse candle layout: [0]ts_ms [1]open [2]close [3]high [4]low [5]volume
"""

import numpy as np
from datetime import datetime, timezone

TS, OPEN, CLOSE, HIGH, LOW, VOL = 0, 1, 2, 3, 4, 5

SLIP = 0.0005          # 0.05% slippage applied in go_long / go_short
MIN_FVG_PCT = 0.0005   # minimum FVG size as fraction of price


# ── Session ───────────────────────────────────────────────────────────────────

def get_session(ts_ms: int) -> str:
    h = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc)
    h = h.hour + h.minute / 60.0
    if 8.0  <= h < 11.0:  return 'london_kz'
    if 13.5 <= h < 16.0:  return 'newyork_kz'
    if 0.0  <= h <  8.0:  return 'asian'
    if 8.0  <= h < 13.0:  return 'london'
    if 13.0 <= h < 22.0:  return 'newyork'
    return 'other'

def in_killzone(ts_ms: int) -> bool:
    return get_session(ts_ms) in ('london_kz', 'newyork_kz')


# ── Swing levels (completed candles only, no look-ahead) ──────────────────────

def swing_low(candles: np.ndarray, n: int = 20) -> float:
    """Lowest low of the n completed candles BEFORE the current bar."""
    return float(np.min(candles[-(n + 1):-1, LOW]))

def swing_high(candles: np.ndarray, n: int = 20) -> float:
    return float(np.max(candles[-(n + 1):-1, HIGH]))


# ── Temporal sweep detection (sweep must be MIN_AGO+ bars OLD) ────────────────

def recent_sweep_bull(candles: np.ndarray,
                      min_ago: int = 1,
                      max_ago: int = 10,
                      swing_n: int = 20) -> tuple[bool, int]:
    """
    Bullish sweep: a candle's wick went below the swing low of
    the bars before IT and then its close came back above that low.

    min_ago / max_ago: how many bars before the CURRENT bar to search.
    Returns (found, bars_ago).

    Temporal guarantee: sweep_bar index >= min_ago ensures the sweep
    is CONFIRMED HISTORY — not the same bar we're evaluating entry on.
    """
    n = len(candles)
    for offset in range(min_ago, min(max_ago + 1, n - swing_n - 2)):
        # bar that is `offset` bars before the current bar
        bar = candles[-(offset + 1)]
        ctx = candles[:-(offset + 1)]
        if len(ctx) < swing_n + 2:
            continue
        sl = float(np.min(ctx[-(swing_n + 1):-1, LOW]))
        if bar[LOW] < sl and bar[CLOSE] > sl:
            return True, offset + 1
    return False, -1


def recent_sweep_bear(candles: np.ndarray,
                      min_ago: int = 1,
                      max_ago: int = 10,
                      swing_n: int = 20) -> tuple[bool, int]:
    """Bearish sweep: wick above swing high, close below it."""
    n = len(candles)
    for offset in range(min_ago, min(max_ago + 1, n - swing_n - 2)):
        bar = candles[-(offset + 1)]
        ctx = candles[:-(offset + 1)]
        if len(ctx) < swing_n + 2:
            continue
        sh = float(np.max(ctx[-(swing_n + 1):-1, HIGH]))
        if bar[HIGH] > sh and bar[CLOSE] < sh:
            return True, offset + 1
    return False, -1


# ── Fair Value Gap (with minimum size filter) ─────────────────────────────────

def bullish_fvg_min(candles: np.ndarray,
                    lookback: int = 10,
                    min_pct: float = MIN_FVG_PCT):
    """
    Bullish FVG: candle[i-2].high < candle[i].low
    Gap must be >= min_pct * midprice to filter crypto noise.
    Returns (low, high, mid) or None.
    """
    n = len(candles)
    for i in range(n - 1, max(n - lookback, 2), -1):
        lo = candles[i - 2, HIGH]
        hi = candles[i,     LOW]
        if hi > lo:
            mid = (lo + hi) / 2.0
            if (hi - lo) >= min_pct * mid:
                return lo, hi, mid
    return None


def bearish_fvg_min(candles: np.ndarray,
                    lookback: int = 10,
                    min_pct: float = MIN_FVG_PCT):
    """Bearish FVG: candle[i-2].low > candle[i].high, with min size."""
    n = len(candles)
    for i in range(n - 1, max(n - lookback, 2), -1):
        hi = candles[i - 2, LOW]
        lo = candles[i,     HIGH]
        if hi > lo:
            mid = (lo + hi) / 2.0
            if (hi - lo) >= min_pct * mid:
                return lo, hi, mid
    return None


def bullish_fvg_after(candles: np.ndarray,
                      formed_after_bars_ago: int,
                      min_pct: float = MIN_FVG_PCT):
    """
    Bullish FVG that formed AFTER a specific point in history.
    formed_after_bars_ago: only scan candles newer than this index.
    This prevents using a FVG that pre-dates the sweep we're reacting to.
    """
    if formed_after_bars_ago <= 2:
        return None
    recent = candles[-formed_after_bars_ago:]
    if len(recent) < 3:
        return None
    return bullish_fvg_min(recent, lookback=len(recent), min_pct=min_pct)


def bearish_fvg_after(candles: np.ndarray,
                      formed_after_bars_ago: int,
                      min_pct: float = MIN_FVG_PCT):
    if formed_after_bars_ago <= 2:
        return None
    recent = candles[-formed_after_bars_ago:]
    if len(recent) < 3:
        return None
    return bearish_fvg_min(recent, lookback=len(recent), min_pct=min_pct)


# ── Order Block ───────────────────────────────────────────────────────────────

def bullish_ob(candles: np.ndarray, search_back: int = 25):
    """Last bearish candle (close < open) in the search region."""
    region = candles[-(search_back + 5):-5]
    for i in range(len(region) - 1, -1, -1):
        if region[i, CLOSE] < region[i, OPEN]:
            return float(region[i, LOW]), float(region[i, HIGH])
    return None


def bearish_ob(candles: np.ndarray, search_back: int = 25):
    """Last bullish candle (close > open) in the search region."""
    region = candles[-(search_back + 5):-5]
    for i in range(len(region) - 1, -1, -1):
        if region[i, CLOSE] > region[i, OPEN]:
            return float(region[i, LOW]), float(region[i, HIGH])
    return None


# ── Break of Structure + pullback detection ───────────────────────────────────

def detect_bos_pullback_long(candles: np.ndarray,
                              bos_lookback: int = 8,
                              swing_n: int = 20):
    """
    Scan the last bos_lookback bars for a bullish BOS:
      a bar whose close > swing_high computed from bars BEFORE it.
    If found, check that the current close is BELOW that BOS bar's close
    (price has pulled back since the BOS).

    Returns (found, bos_bars_ago, swing_high_broken).
    Temporal guarantee: bos_bars_ago >= 2, so BOS is confirmed history.
    """
    n = len(candles)
    for offset in range(2, min(bos_lookback + 2, n - swing_n - 2)):
        bos_bar = candles[-(offset + 1)]
        prior   = candles[:-(offset + 1)]
        if len(prior) < swing_n + 2:
            continue
        sh = float(np.max(prior[-(swing_n + 1):-1, HIGH]))
        if bos_bar[CLOSE] > sh:
            # BOS confirmed; has current price pulled back?
            current_close = candles[-1, CLOSE]
            if current_close < bos_bar[CLOSE]:
                return True, offset + 1, sh
    return False, -1, 0.0


def detect_bos_pullback_short(candles: np.ndarray,
                               bos_lookback: int = 8,
                               swing_n: int = 20):
    """Bearish BOS: close < recent swing low, followed by a pullback up."""
    n = len(candles)
    for offset in range(2, min(bos_lookback + 2, n - swing_n - 2)):
        bos_bar = candles[-(offset + 1)]
        prior   = candles[:-(offset + 1)]
        if len(prior) < swing_n + 2:
            continue
        sl = float(np.min(prior[-(swing_n + 1):-1, LOW]))
        if bos_bar[CLOSE] < sl:
            current_close = candles[-1, CLOSE]
            if current_close > bos_bar[CLOSE]:
                return True, offset + 1, sl
    return False, -1, 0.0


# ── ATR pullback zone (replaces Fibonacci OTE) ───────────────────────────────

def atr_zone_long(candles: np.ndarray,
                  atr_mult_lo: float = 0.25,
                  atr_mult_hi: float = 1.5,
                  swing_n: int = 20):
    """
    For LONG entries: price should be near but above the recent swing low.
    Zone = [swing_low + atr_mult_lo*ATR,  swing_low + atr_mult_hi*ATR]

    Rationale (replaces Fib 61.8-78.6%):
      - Too close to swing low → likely broken → skip (atr_mult_lo buffer)
      - Too far from swing low → pullback is shallow, not "deep" enough → skip
      - Within this band = "meaningful pullback with structure still intact"
    """
    import jesse.indicators as ta
    atr_val = ta.atr(candles, 14)
    if atr_val is None or np.isnan(atr_val) or float(atr_val) == 0:
        return None
    atr = float(atr_val)
    sl  = swing_low(candles, swing_n)
    return sl + atr_mult_lo * atr, sl + atr_mult_hi * atr


def atr_zone_short(candles: np.ndarray,
                   atr_mult_lo: float = 0.25,
                   atr_mult_hi: float = 1.5,
                   swing_n: int = 20):
    """For SHORT entries: price near but below recent swing high."""
    import jesse.indicators as ta
    atr_val = ta.atr(candles, 14)
    if atr_val is None or np.isnan(atr_val) or float(atr_val) == 0:
        return None
    atr = float(atr_val)
    sh  = swing_high(candles, swing_n)
    return sh - atr_mult_hi * atr, sh - atr_mult_lo * atr


# ── EMA trend bias ────────────────────────────────────────────────────────────

def _safe_ema(candles, period):
    try:
        import jesse.indicators as ta
        v = ta.ema(candles, period)
        return None if (v is None or np.isnan(float(v))) else float(v)
    except Exception:
        return None

def bias_bull(candles: np.ndarray, period: int = 50) -> bool:
    half = period // 2
    if len(candles) < period + half + 2:
        return False
    now  = _safe_ema(candles,        period)
    prev = _safe_ema(candles[:-half], period)
    return (now is not None) and (prev is not None) and (now > prev)

def bias_bear(candles: np.ndarray, period: int = 50) -> bool:
    half = period // 2
    if len(candles) < period + half + 2:
        return False
    now  = _safe_ema(candles,        period)
    prev = _safe_ema(candles[:-half], period)
    return (now is not None) and (prev is not None) and (now < prev)


# ── ATR helper ────────────────────────────────────────────────────────────────

def safe_atr(candles: np.ndarray, period: int = 14) -> float:
    try:
        import jesse.indicators as ta
        v = ta.atr(candles, period)
        return float(v) if (v is not None and not np.isnan(float(v))) else 0.0
    except Exception:
        return 0.0


# ── Daily trade limiter ───────────────────────────────────────────────────────

def daily_trade_allowed(vars_dict: dict, ts_ms: int, max_per_day: int = 1) -> bool:
    """
    Returns True and increments counter if under daily limit.
    Call ONCE per trade (in go_long / go_short), not in should_long.
    """
    today = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).date()
    if vars_dict.get('_day') != today:
        vars_dict['_day']   = today
        vars_dict['_count'] = 0
    if vars_dict['_count'] >= max_per_day:
        return False
    vars_dict['_count'] += 1
    return True


def daily_under_limit(vars_dict: dict, ts_ms: int, max_per_day: int = 1) -> bool:
    """Peek (no increment) — use in should_long / should_short."""
    today = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).date()
    if vars_dict.get('_day') != today:
        return True
    return vars_dict.get('_count', 0) < max_per_day
