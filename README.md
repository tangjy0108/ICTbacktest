# Crypto Backtest — Jesse Framework

系統化加密貨幣策略回測專案，基於 [Jesse](https://github.com/jesse-ai/jesse) 框架。

測試三種含 ICT filter 的量化策略，對比有無 filter 的差異，評估哪個組合最值得實盤部署。

---

## 專案結構

```
newtest/
├── config.py                        # 交易所設定 (Binance Futures, fee=0.04%)
├── routes.py                        # 每次回測前自動更新的路由
├── .env.example                     # 環境變數範本
├── requirements.txt                 # Python 依賴
├── strategies/
│   ├── Breakout_ICT/                # 策略1：Breakout + Sweep (有 ICT filter)
│   ├── Breakout_NoICT/              # 策略1：Breakout (無 filter，baseline)
│   ├── TrendPullback_ICT/           # 策略2：Trend + Pullback (有 ICT filter)
│   ├── TrendPullback_NoICT/         # 策略2：Trend + Pullback (無 filter)
│   ├── RSI_Reversion_ICT/           # 策略3：RSI Mean Reversion (有 ICT filter)
│   └── RSI_Reversion_NoICT/         # 策略3：RSI (無 filter)
├── scripts/
│   ├── import_candles.sh            # 一次性匯入歷史K線
│   ├── run_all_backtests.sh         # 執行所有組合回測 (54 runs)
│   └── generate_report.py          # 分析結果並輸出報告
├── results/                         # 回測 JSON 輸出與分析報告
└── storage/                         # Jesse 內部使用
```

---

## 快速開始

### 1. 安裝 Python 環境

需要 **Python 3.9+**。

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 安裝 Jesse

```bash
pip install jesse
```

驗證安裝：

```bash
jesse --version
```

### 3. 設定環境變數

```bash
cp .env.example .env
```

預設使用 SQLite（不需要設定 DB 密碼），`.env` 可直接使用不修改。

### 4. 初始化 Jesse 資料庫

```bash
jesse make-migration
jesse migrate
```

### 5. 匯入歷史 K 線（執行一次即可）

從 Binance Futures 下載 BTC/ETH/ADA 的歷史資料：

```bash
bash scripts/import_candles.sh
```

> 此步驟需要網路連線，下載量約 1~3 GB，時間視網速而定。
> 資料從 2023-10-01 開始，確保 warmup 夠用。

### 6. 執行所有回測

```bash
bash scripts/run_all_backtests.sh
```

共 **54 組回測**（6 策略 × 3 幣種 × 3 時間框架），結果儲存至 `results/`。

預估時間：依主機速度不同，約 30~120 分鐘。

### 7. 產生分析報告

```bash
python scripts/generate_report.py
```

輸出：
- Console：完整結果表格 + ICT 比較 + 推薦組合
- `results/summary_report.md`：Markdown 格式報告

---

## 策略說明

### Strategy 1：Breakout + Liquidity Sweep

| 版本 | 進場條件 |
|------|----------|
| **ICT** | Close > 前20根最高價 **且** 當根低點掃過前10根最低價後收回（sweep + recovery） |
| **Baseline** | Close > 前20根最高價（只有 breakout） |

- SL：sweep 低點  
- TP：2R

### Strategy 2：Trend + Pullback

| 版本 | 進場條件 |
|------|----------|
| **ICT** | Close > SMA(50)，\|Close - SMA(20)\| < ATR，且回撤幅度 ≤ 1× ATR |
| **Baseline** | Close > SMA(50)，\|Close - SMA(20)\| < ATR |

- SL：最近10根 swing low  
- TP：2R

### Strategy 3：RSI Mean Reversion

| 版本 | 進場條件 |
|------|----------|
| **ICT** | RSI(14) < 30 **且** 當根低點掃過前根低點後收回 |
| **Baseline** | RSI(14) < 30（只有超賣條件） |

- SL：當根 low  
- TP：2R

---

## 回測設定

| 參數 | 值 |
|------|----|
| 交易所 | Binance Futures |
| 幣種 | BTC-USDT, ETH-USDT, ADA-USDT |
| 時間區間 | 2024-01-01 ~ 2026-01-01 |
| K 線 | 15m, 1h, 4h |
| 手續費 | 0.04%（taker，Binance Futures 標準） |
| 起始資金 | 10,000 USDT |
| 每筆風險 | 2% |
| 槓桿 | 1× (cross) |
| Warmup | 210 candles |

---

## 評估標準

| 指標 | 通過門檻 |
|------|----------|
| Profit Factor | ≥ 1.3 |
| Max Drawdown | ≤ 30% |
| 交易筆數 | ≥ 100 |

三項同時滿足才標記 `✅ PASS`。

---

## 輸出報告格式

```
| Strategy | Symbol | TF | Trades | Win% | Return% | PF | MDD% | Hold | Grade |
```

---

## 單獨執行特定回測

如果只想跑單一組合，直接編輯 `routes.py`，然後執行：

```bash
# 編輯 routes.py，設定想要的策略/幣種/TF
jesse backtest 2024-01-01 2026-01-01 --json
```

---

## 需要安裝的套件一覽

| 套件 | 用途 |
|------|------|
| `jesse>=0.44.0` | 回測引擎 |
| `pandas>=1.5.0` | 結果分析 |
| `numpy>=1.23.0` | 指標計算 |
| `matplotlib>=3.6.0` | Equity curve（選用） |
| `tabulate>=0.9.0` | 表格輸出 |
| `python-dotenv>=0.21.0` | 環境變數 |

---

## 常見問題

**Q: Jesse 匯入 K 線失敗？**  
A: 確認 `.env` 中 `DB_DRIVER=sqlite`，並已執行 `jesse migrate`。

**Q: `should_long` 回傳 False 但條件看起來符合？**  
A: 確認 Jesse 的 warmup 已完成（前210根用於初始化指標）。

**Q: 回測速度很慢？**  
A: 15m 資料量最大，可先用 1h 或 4h 測試邏輯是否正確。

**Q: 想加入空單策略？**  
A: 在各策略的 `should_short()` 和 `go_short()` 補充對應邏輯（鏡像多單條件）。

---

## GitHub 推送

```bash
git init
git add .
git commit -m "Add Jesse backtest project: 3 strategies × ICT filter comparison"
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```
