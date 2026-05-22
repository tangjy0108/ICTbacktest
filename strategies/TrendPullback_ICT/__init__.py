from jesse.strategies import Strategy
import jesse.indicators as ta
from jesse import utils
import numpy as np


class TrendPullback_ICT(Strategy):
    """
    Strategy 2: Trend + Pullback  [WITH ICT Filter]

    Entry Conditions:
      Core      : close > SMA(50)  → uptrend confirmed
      Pullback  : |close - SMA(20)| < ATR(14)  → price is near SMA20
                  AND close > SMA(50)
      ICT Filter: pullback wick depth <= 1× ATR (no over-extension)

    SL : recent swing low (lowest low of previous 10 candles)
    TP : 2R
    """

    SMA_FAST  = 20
    SMA_SLOW  = 50
    ATR_PER   = 14
    RISK_PCT  = 2

    def should_long(self) -> bool:
        if len(self.candles) < self.SMA_SLOW + 2:
            return False

        sma20 = ta.sma(self.candles, self.SMA_FAST)
        sma50 = ta.sma(self.candles, self.SMA_SLOW)
        atr   = ta.atr(self.candles, self.ATR_PER)

        if sma20 is None or sma50 is None or atr is None or atr == 0:
            return False

        # Core: uptrend
        if not (self.close > sma50):
            return False

        # Pullback: price touching SMA20 zone
        near_sma20 = abs(self.close - sma20) < atr
        if not near_sma20:
            return False

        # ICT Filter: pullback wick not deeper than 1× ATR below SMA20
        wick_depth = sma20 - self.candles[-1, 4]  # sma20 - current low
        return wick_depth <= atr

    def should_short(self) -> bool:
        return False

    def should_cancel_entry(self) -> bool:
        return True

    def go_long(self):
        entry     = self.price
        prev_lows = self.candles[-11:-1, 4]
        stop      = np.min(prev_lows)

        if entry <= stop or stop <= 0:
            return

        take_profit = entry + 2.0 * (entry - stop)
        qty = utils.risk_to_qty(
            self.available_margin, self.RISK_PCT, entry, stop, self.fee_rate
        )
        if qty <= 0:
            return

        self.buy         = qty, entry
        self.stop_loss   = qty, stop
        self.take_profit = qty, take_profit

    def go_short(self):
        pass

    def update_position(self):
        pass
