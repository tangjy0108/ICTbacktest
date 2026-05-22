#!/usr/bin/env python3
"""
Backtest analysis with INCREMENTAL ICT contribution + SESSION × DIRECTION breakdown.

Reads:
  results/json/*.json        - overall metrics per run
  results/csv/*_trades.csv   - individual trade list (for session analysis)

Outputs:
  Console tables (full results + incremental comparison + session breakdown + recommendations)
  results/summary_report.md
"""

import json
import os
import re
import sys
from pathlib import Path
from datetime import datetime, timezone

try:
    import pandas as pd
    from tabulate import tabulate
except ImportError:
    print("pip install pandas tabulate")
    sys.exit(1)

# ── Constants ────────────────────────────────────────────────────────────────

MIN_TRADES = 100
MIN_PF     = 1.3
MAX_MDD    = 30.0   # percent, abs value

FAMILIES = {
    'BO': {
        'v1': 'Breakout baseline (20-bar swing)',
        'v2': '+ temporal liquidity sweep (1-10 bars prior)',
        'v3': '+ Kill Zone filter + 1 trade/day cap',
    },
    'SC': {
        'v1': 'BOS + pullback baseline',
        'v2': '+ Order Block retest',
        'v3': '+ pre-BOS sweep → MSS upgrade',
    },
    'PB': {
        'v1': 'EMA pullback baseline',
        'v2': '+ ATR-based OTE zone [0.25–1.5×ATR]',
        'v3': '+ FVG or OB confluence inside zone',
    },
}

SESSION_ORDER = ['asian', 'london_kz', 'london', 'newyork_kz', 'newyork', 'other']
SESSION_LABEL = {
    'asian':      'Asian      (00-08 UTC)',
    'london_kz':  'London KZ  (08-11 UTC)',
    'london':     'London     (08-16 UTC)',
    'newyork_kz': 'NY KZ      (13:30-16 UTC)',
    'newyork':    'New York   (13-22 UTC)',
    'other':      'Other      (22-24 UTC)',
}

# ── Session classifier ────────────────────────────────────────────────────────

def get_session(ts_ms: float) -> str:
    try:
        h = datetime.fromtimestamp(float(ts_ms) / 1000, tz=timezone.utc)
        h = h.hour + h.minute / 60.0
    except Exception:
        return 'other'

    if 8.0  <= h < 11.0: return 'london_kz'
    if 13.5 <= h < 16.0: return 'newyork_kz'
    if 0.0  <= h <  8.0: return 'asian'
    if 8.0  <= h < 13.0: return 'london'
    if 13.0 <= h < 22.0: return 'newyork'
    return 'other'


def parse_opened_at(val) -> float | None:
    if val is None:
        return None
    try:
        v = float(val)
        return v * 1000 if v < 1e12 else v
    except (ValueError, TypeError):
        pass
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M'):
        try:
            dt = datetime.strptime(str(val)[:19], fmt).replace(tzinfo=timezone.utc)
            return dt.timestamp() * 1000
        except ValueError:
            pass
    return None


# ── Filename → (strategy, symbol, timeframe) ─────────────────────────────────

def parse_tag(stem: str):
    """
    Tag format: <Family>_<version>_<SYM>_USDT_<TF>
    e.g. BO_v1_BTC_USDT_1h  →  strategy='BO_v1', symbol='BTC-USDT', tf='1h'
    """
    parts = stem.split('_')
    tf    = parts[-1]
    sym   = parts[-3] + '-' + parts[-2]   # BTC + USDT
    strat = '_'.join(parts[:-3])           # BO_v1
    return strat, sym, tf


# ── JSON metrics parser ───────────────────────────────────────────────────────

def load_json_metrics(path: Path) -> dict | None:
    try:
        with open(path) as f:
            d = json.load(f)
        m = d.get('metrics') or d.get('data', {}).get('metrics') or d

        def g(*keys, default=0):
            for k in keys:
                v = m.get(k)
                if v is not None:
                    return v
            return default

        total   = int(g('total_trades', 'total_closed_trades', default=0))
        wins    = int(g('winning_trades', default=0))
        wr      = round(wins / total * 100, 1) if total else 0
        net_pct = round(float(g('net_profit_percentage', 'total_return_percentage', default=0)), 2)
        pf      = round(float(g('profit_factor', default=0)), 2)
        mdd     = abs(float(g('max_drawdown', default=0)))
        if mdd <= 1.0:
            mdd = mdd * 100
        mdd  = round(mdd, 2)
        hold = str(g('average_holding_period', 'avg_holding_time', default='N/A'))

        return dict(trades=total, win_rate=wr, return_pct=net_pct,
                    pf=pf, mdd=mdd, avg_hold=hold)
    except Exception as e:
        print(f"  [warn] {path.name}: {e}")
        return None


# ── CSV trades loader ─────────────────────────────────────────────────────────

def load_trades_csv(path: Path) -> pd.DataFrame | None:
    try:
        df = pd.read_csv(path)
        df.columns = [c.strip().lower().replace(' ', '_') for c in df.columns]
        return df
    except Exception as e:
        print(f"  [warn] {path.name}: {e}")
        return None


def session_stats(trades: pd.DataFrame) -> pd.DataFrame:
    col_map = {}
    for c in trades.columns:
        if 'opened' in c or 'open_time' in c or c == 'opened_at':
            col_map['opened_at'] = c
        if c in ('type', 'side', 'trade_type', 'direction'):
            col_map['direction'] = c
        if c in ('pnl', 'profit_loss', 'net_profit'):
            col_map['pnl'] = c
        if c in ('pnl_percentage', 'return_pct', 'pnl_pct'):
            col_map['pnl_pct'] = c

    if 'opened_at' not in col_map or 'direction' not in col_map:
        return pd.DataFrame()

    df = trades.copy()
    df['_session']   = df[col_map['opened_at']].apply(
        lambda x: get_session(parse_opened_at(x) or 0)
    )
    df['_direction'] = df[col_map['direction']].str.lower().str.strip()
    pnl_col          = col_map.get('pnl') or col_map.get('pnl_pct')

    rows = []
    for (sess, dirn), grp in df.groupby(['_session', '_direction']):
        n = len(grp)
        if pnl_col:
            pnl_vals   = grp[pnl_col].astype(float)
            wins       = int((pnl_vals > 0).sum())
            gross_win  = pnl_vals[pnl_vals > 0].sum()
            gross_loss = abs(pnl_vals[pnl_vals < 0].sum())
            pf  = round(gross_win / gross_loss, 2) if gross_loss > 0 else 9.99
            avg = round(pnl_vals.mean(), 3)
            wr  = round(wins / n * 100, 1)
        else:
            wins = wr = pf = avg = 'N/A'

        rows.append({
            'Session':   SESSION_LABEL.get(sess, sess),
            'Direction': dirn.capitalize(),
            'Trades':    n,
            'Win%':      wr,
            'PF':        pf,
            'Avg PnL':   avg,
        })

    sorder = {v: i for i, v in enumerate(SESSION_LABEL.values())}
    result = pd.DataFrame(rows)
    if not result.empty:
        result['_so'] = result['Session'].map(lambda x: sorder.get(x, 99))
        result = result.sort_values(['_so', 'Direction']).drop('_so', axis=1)
    return result


# ── Grade ─────────────────────────────────────────────────────────────────────

def grade(t, p, m):
    if t >= MIN_TRADES and p >= MIN_PF and m <= MAX_MDD:
        return '✅ PASS'
    if p >= MIN_PF or (t >= MIN_TRADES and m <= MAX_MDD):
        return '⚠️  MARGINAL'
    return '❌ FAIL'


# ── Incremental comparison (v1 → v2 → v3 per family) ─────────────────────────

def build_incremental_table(df: pd.DataFrame) -> pd.DataFrame:
    """
    For each family (BO/SC/PB) × symbol × TF show PF progression
    v1 → v2 → v3 with delta columns so we can see which ICT layer adds edge.
    """
    rows = []
    symbols    = sorted(df.Symbol.unique())
    timeframes = sorted(df.TF.unique())

    for fam, descs in FAMILIES.items():
        for sym in symbols:
            for tf in timeframes:
                pf = {}
                for ver in ('v1', 'v2', 'v3'):
                    strat = f'{fam}_{ver}'
                    sub = df[(df.Strategy == strat) & (df.Symbol == sym) & (df.TF == tf)]
                    pf[ver] = sub.iloc[0]['PF'] if not sub.empty else None

                if all(v is None for v in pf.values()):
                    continue

                def fmt(v):
                    return f'{v:.2f}' if v is not None else '—'

                def delta(a, b):
                    if a is None or b is None:
                        return '—'
                    d = round(b - a, 2)
                    return f'+{d:.2f}' if d >= 0 else f'{d:.2f}'

                # determine best version
                valid = {v: p for v, p in pf.items() if p is not None}
                best_ver = max(valid, key=valid.get) if valid else '—'
                best_pf  = valid.get(best_ver, 0)
                verdict  = f'{fam}_{best_ver} ★' if best_pf >= MIN_PF else f'{fam}_{best_ver}'

                rows.append({
                    'Family': fam,
                    'Symbol': sym,
                    'TF':     tf,
                    'PF_v1':  fmt(pf['v1']),
                    'PF_v2':  fmt(pf['v2']),
                    'PF_v3':  fmt(pf['v3']),
                    'Δv1→v2': delta(pf['v1'], pf['v2']),
                    'Δv2→v3': delta(pf['v2'], pf['v3']),
                    'Best':   verdict,
                })

    return pd.DataFrame(rows)


def incremental_summary(inc_df: pd.DataFrame) -> list[str]:
    """Summarise which ICT layer improved PF most often."""
    lines = []
    for fam, descs in FAMILIES.items():
        sub = inc_df[inc_df.Family == fam].copy()
        if sub.empty:
            continue

        def count_positive(col):
            return (sub[col].apply(
                lambda x: isinstance(x, str) and x not in ('—',) and float(x) > 0
            )).sum()

        pos12 = count_positive('Δv1→v2')
        pos23 = count_positive('Δv2→v3')
        total = len(sub)
        lines.append(
            f'  **{fam}**: v1→v2 improved PF in {pos12}/{total} combos '
            f'({descs["v2"]}); '
            f'v2→v3 improved in {pos23}/{total} combos '
            f'({descs["v3"]})'
        )
    return lines


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    base       = Path(__file__).parent.parent / 'results'
    json_files = sorted((base / 'json').glob('*.json'))
    csv_files  = {p.stem.replace('_trades', ''): p
                  for p in sorted((base / 'csv').glob('*_trades.csv'))}

    if not json_files:
        print("No JSON results found. Run scripts/run_all_backtests.sh first.")
        sys.exit(1)

    # ── Overall results table ─────────────────────────────────────────────────
    rows = []
    for jp in json_files:
        strat, sym, tf = parse_tag(jp.stem)
        m = load_json_metrics(jp)
        if m is None:
            continue
        rows.append({
            'Strategy': strat, 'Symbol': sym, 'TF': tf,
            'Trades':   m['trades'],
            'Win%':     m['win_rate'],
            'Return%':  m['return_pct'],
            'PF':       m['pf'],
            'MDD%':     m['mdd'],
            'Hold':     m['avg_hold'],
            'Grade':    grade(m['trades'], m['pf'], m['mdd']),
        })

    df = pd.DataFrame(rows)

    print('\n' + '=' * 110)
    print('OVERALL RESULTS  (2024-01-01 → 2026-01-01 | Binance Futures)')
    print('=' * 110)
    print(tabulate(df.sort_values(['Strategy', 'Symbol', 'TF']),
                   headers='keys', tablefmt='github', showindex=False))

    # ── Incremental ICT contribution ──────────────────────────────────────────
    inc_df = build_incremental_table(df)
    if not inc_df.empty:
        print('\n' + '=' * 110)
        print('INCREMENTAL ICT CONTRIBUTION  (v1 = baseline, each version adds one ICT condition)')
        print('=' * 110)
        print('  BO: v2 adds temporal sweep  |  v3 adds Kill Zone + 1 trade/day')
        print('  SC: v2 adds OB retest       |  v3 upgrades BOS → MSS (pre-BOS sweep)')
        print('  PB: v2 adds ATR OTE zone    |  v3 adds FVG/OB confluence')
        print()
        print(tabulate(inc_df, headers='keys', tablefmt='github', showindex=False))

        print('\n── ICT Layer Effectiveness ──')
        for line in incremental_summary(inc_df):
            print(line)

    # ── Session × Direction breakdown ─────────────────────────────────────────
    print('\n' + '=' * 110)
    print('SESSION × DIRECTION BREAKDOWN  (from trade CSV)')
    print('=' * 110)
    print('Columns: Win% and PF computed from individual trade PnL\n')

    all_session_rows = []
    for tag, csv_path in csv_files.items():
        strat, sym, tf = parse_tag(tag)
        trades_df = load_trades_csv(csv_path)
        if trades_df is None or trades_df.empty:
            continue
        ss = session_stats(trades_df)
        if ss.empty:
            continue
        ss.insert(0, 'TF',       tf)
        ss.insert(0, 'Symbol',   sym)
        ss.insert(0, 'Strategy', strat)
        all_session_rows.append(ss)

    sess_df = pd.DataFrame()
    if all_session_rows:
        sess_df = pd.concat(all_session_rows, ignore_index=True)
        print(tabulate(sess_df, headers='keys', tablefmt='github', showindex=False))

        print('\n' + '─' * 110)
        print('TOP SESSION × DIRECTION EDGES  (PF ≥ 1.3 and Trades ≥ 20 in session)')
        print('─' * 110)
        if 'PF' in sess_df.columns:
            top = sess_df[
                (sess_df['PF'].apply(lambda x: isinstance(x, (int, float)) and x >= MIN_PF)) &
                (sess_df['Trades'] >= 20)
            ].sort_values('PF', ascending=False).head(20)
            if not top.empty:
                print(tabulate(top, headers='keys', tablefmt='github', showindex=False))
            else:
                print('No session met PF ≥ 1.3 with ≥ 20 trades.')
    else:
        print('No trade CSVs found. Re-run backtests with --csv flag.')

    # ── Passing combinations ──────────────────────────────────────────────────
    passing = df[df.Grade == '✅ PASS'].sort_values('PF', ascending=False)
    print('\n' + '=' * 110)
    print(f'PASSING COMBINATIONS  (PF ≥ {MIN_PF}  |  MDD ≤ {MAX_MDD}%  |  Trades ≥ {MIN_TRADES})')
    print('=' * 110)
    if passing.empty:
        print('No combination passed all three criteria.')
    else:
        print(tabulate(passing, headers='keys', tablefmt='github', showindex=False))

    # ── Recommendation ────────────────────────────────────────────────────────
    rec = build_recommendation(df, passing, sess_df, inc_df)
    print('\n' + '=' * 110)
    print('ANALYSIS & RECOMMENDATION')
    print('=' * 110)
    print(rec)

    # ── Save markdown report ──────────────────────────────────────────────────
    report_path = base / 'summary_report.md'
    with open(report_path, 'w') as f:
        f.write('# ICT Backtest Summary Report\n\n')
        f.write('**Period**: 2024-01-01 → 2026-01-01  |  **Exchange**: Binance Futures\n\n')
        f.write('**Families**:\n')
        for fam, descs in FAMILIES.items():
            f.write(f'- **{fam}**: {descs["v1"]}  →  {descs["v2"]}  →  {descs["v3"]}\n')
        f.write('\n## Overall Results\n\n')
        f.write(tabulate(df.sort_values(['Strategy', 'Symbol', 'TF']),
                         headers='keys', tablefmt='github', showindex=False))
        f.write('\n\n## Incremental ICT Contribution\n\n')
        if not inc_df.empty:
            f.write(tabulate(inc_df, headers='keys', tablefmt='github', showindex=False))
            f.write('\n\n### ICT Layer Effectiveness\n\n')
            for line in incremental_summary(inc_df):
                f.write(line + '\n')
        f.write('\n\n## Session × Direction Breakdown\n\n')
        if not sess_df.empty:
            f.write(tabulate(sess_df, headers='keys', tablefmt='github', showindex=False))
        f.write('\n\n## Analysis & Recommendation\n\n')
        f.write(rec)
    print(f'\nReport saved → {report_path}')


def build_recommendation(df, passing, sess_df, inc_df=None):
    lines = []

    # Best strategy per family
    for fam in FAMILIES:
        fam_df = df[df.Strategy.str.startswith(fam + '_')]
        if fam_df.empty:
            continue
        best_row = fam_df.loc[fam_df['PF'].idxmax()]
        lines.append(
            f'**Best {fam} variant**: {best_row["Strategy"]}  |  '
            f'{best_row["Symbol"]}  |  {best_row["TF"]}  →  PF = {best_row["PF"]:.2f}'
        )

    # Best TF
    tf_pf = df.groupby('TF')['PF'].mean().sort_values(ascending=False)
    lines.append(f'**Best timeframe overall**: {tf_pf.index[0]}  '
                 f'(avg PF = {tf_pf.iloc[0]:.2f})')

    # Best symbol
    sym_pf = df.groupby('Symbol')['PF'].mean().sort_values(ascending=False)
    lines.append(f'**Best symbol overall**: {sym_pf.index[0]}  '
                 f'(avg PF = {sym_pf.iloc[0]:.2f})')

    # ICT layer effectiveness summary
    if inc_df is not None and not inc_df.empty:
        lines.append('**Which ICT conditions added edge?**')
        lines.extend(incremental_summary(inc_df))

    # Best session edge
    if not sess_df.empty and 'PF' in sess_df.columns:
        try:
            top_sess = sess_df[sess_df['PF'].apply(
                lambda x: isinstance(x, (int, float)) and x > 0
            )].sort_values('PF', ascending=False).iloc[0]
            lines.append(
                f'**Best session edge**: {top_sess["Strategy"]} | {top_sess["Symbol"]} | '
                f'{top_sess["TF"]} | {top_sess["Session"]} | {top_sess["Direction"]}  '
                f'→ PF = {top_sess["PF"]}'
            )
        except Exception:
            pass

    # Top recommendation
    if not passing.empty:
        top = passing.iloc[0]
        lines.append(
            f'\n**RECOMMENDED FOR LIVE DEPLOYMENT**: '
            f'{top["Strategy"]}  |  {top["Symbol"]}  |  {top["TF"]}\n'
            f'  Trades = {top["Trades"]}  Win% = {top["Win%"]}  '
            f'Return = {top["Return%"]}%  PF = {top["PF"]}  MDD = {top["MDD%"]}%\n'
            f'  Reason: highest PF among combinations meeting all three deployment thresholds.'
        )
    else:
        lines.append(
            '\n**No combination passed all thresholds** — '
            'review strategy parameters or extend backtest period before live deployment.'
        )

    return '\n\n'.join(lines)


if __name__ == '__main__':
    main()
