from jesse.strategies import Strategy
import jesse.indicators as ta
from jesse import utils
import numpy as np


class RSI_Reversion_ICT(Strategy):
    """
    Strategy 3: RSI Mean Reversion  [WITH ICT Filter]

    Entry Conditions:
      Core      : RSI(14) < 30  (oversold)
      ICT Filter: current low < previous candle low (sweep)
                  AND close > previous candle low (recovered)

    SL : current candle low
    TP : 2R
    """

    RSI_PER      = 14
    RSI_OVERSOLD = 30
    RISK_PCT     = 2

    def should_long(self) -> bool:
        if len(self.candles) < self.RSI_PER + 2:
            return False

        rsi = ta.rsi(self.candles, self.RSI_PER)
        if rsi is None:
            return False

        if not (rsi < self.RSI_OVERSOLD):
            return False

        # ICT Filter: sweep of previous candle's low then recovery
        prev_low    = self.candles[-2, 4]
        current_low = self.candles[-1, 4]

        swept     = current_low < prev_low
        recovered = self.close > prev_low
        return swept and recovered

    def should_short(self) -> bool:
        return False

    def should_cancel_entry(self) -> bool:
        return True

    def go_long(self):
        entry = self.price
        stop  = self.candles[-1, 4]  # current candle's low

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
