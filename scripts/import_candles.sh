#!/usr/bin/env bash
# Import historical candle data from Binance Futures
# Run this ONCE before running backtests

set -e

cd "$(dirname "$0")/.."

START_DATE="2023-10-01"   # import extra months for SMA warmup
EXCHANGE="Binance Futures"

SYMBOLS=("BTC-USDT" "ETH-USDT" "ADA-USDT")
TIMEFRAMES=("15m" "1h" "4h")

echo "=== Importing candles from $EXCHANGE ==="
echo "Start date: $START_DATE"
echo ""

for SYMBOL in "${SYMBOLS[@]}"; do
    for TF in "${TIMEFRAMES[@]}"; do
        echo "Importing $SYMBOL  $TF ..."
        jesse import-candles "$EXCHANGE" "$SYMBOL" "$START_DATE"
        echo "  done: $SYMBOL $TF"
    done
done

echo ""
echo "=== All candles imported ==="
