#!/usr/bin/env bash
# Run all strategy × symbol × timeframe combinations
# Saves JSON metrics + CSV trades for each run

set -e
cd "$(dirname "$0")/.."

START="2024-01-01"
END="2026-01-01"

STRATEGIES=(
    "BO_v1"
    "BO_v2"
    "BO_v3"
    "SC_v1"
    "SC_v2"
    "SC_v3"
    "PB_v1"
    "PB_v2"
    "PB_v3"
)
SYMBOLS=("BTC-USDT" "ETH-USDT" "ADA-USDT")
TIMEFRAMES=("15m" "1h" "4h")

mkdir -p results/json results/csv

PASS=0; FAIL=0
TOTAL=$(( ${#STRATEGIES[@]} * ${#SYMBOLS[@]} * ${#TIMEFRAMES[@]} ))
RUN=0

echo "=== $TOTAL backtests  |  $START → $END ==="

for STRATEGY in "${STRATEGIES[@]}"; do
  for SYMBOL in "${SYMBOLS[@]}"; do
    for TF in "${TIMEFRAMES[@]}"; do
      RUN=$(( RUN + 1 ))
      TAG="${STRATEGY}_${SYMBOL//-/_}_${TF}"
      echo "[$RUN/$TOTAL] $TAG"

      # Update routes.py for this run
      cat > routes.py << ROUTES
routes = [
    ('Binance Futures', '$SYMBOL', '$TF', '$STRATEGY'),
]
extra_routes = []
ROUTES

      # Run backtest with both JSON metrics and CSV trades
      if jesse backtest "$START" "$END" --json --csv 2>&1 | tee /tmp/jesse_last.log; then
        # Copy JSON metrics output
        JSON=$(find storage/json -name "*.json" -newer routes.py 2>/dev/null | sort | tail -1)
        [ -n "$JSON" ] && cp "$JSON" "results/json/${TAG}.json"

        # Copy CSV trades output (Jesse saves to storage/csv/)
        CSV=$(find storage/csv -name "*.csv" -newer routes.py 2>/dev/null | sort | tail -1)
        [ -n "$CSV" ] && cp "$CSV" "results/csv/${TAG}_trades.csv"

        echo "  => ok"
        PASS=$(( PASS + 1 ))
      else
        cp /tmp/jesse_last.log "results/${TAG}_error.log"
        echo "  => FAILED"
        FAIL=$(( FAIL + 1 ))
      fi
    done
  done
done

echo ""
echo "=== Done: $PASS ok / $FAIL failed out of $TOTAL ==="
echo "Run:  python scripts/generate_report.py"
