from jesse.strategies import Strategy
import jesse.indicators as ta
from jesse import utils
import numpy as np


class Breakout_NoICT(Strategy):
    """
    Strategy 1: Breakout  [WITHOUT ICT Filter — baseline]

    Entry: close > highest high of previous 20 candles
    SL   : lowest low of previous 10 candles
    TP   : 2R
    """

    LOOKBACK_BREAKOUT = 20
    LOOKBACK_SL       = 10
    RISK_PCT          = 2

    def should_long(self) -> bool:
        if len(self.candles) < self.LOOKBACK_BREAKOUT + 2:
            return False

        prev_highs = self.candles[-(self.LOOKBACK_BREAKOUT + 1):-1, 3]
        return self.close > np.max(prev_highs)

    def should_short(self) -> bool:
        return False

    def should_cancel_entry(self) -> bool:
        return True

    def go_long(self):
        entry = self.price
        prev_lows = self.candles[-(self.LOOKBACK_SL + 1):-1, 4]
        stop = np.min(prev_lows)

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
