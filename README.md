# 7709 Analysis

分析 **7709 南方東英SK海力士每日槓桿(2x)產品**（CSOP SK Hynix Daily (2x) Leveraged Product）的官方 NAV、對標跟蹤、Synthetic NAV，以及分鐘級溢價／折讓。

對標標的：**SK hynix（`000660.KS`／IB `KRX`，韓圜）**，目標為標的每日回報的 **2 倍**（每日於 KRX 收市重置）。

行情一律經 **IBKR TWS／Gateway**（`ib_insync`）；無需 Yahoo Finance。

---

## 專案做過甚麼

| 階段 | 內容 |
|------|------|
| 1. 讀官方日報 | 從 CSOP 每日 `xlsx` 抽出 7709 重要欄位（NAV、設單位、AUM、溢／折等） |
| 2. 對齊輸出 | 終端對齊表（CJK 寬度）+ 中文表頭 CSV |
| 3. NAV ROC | 每單位 NAV 日對日變動（%） |
| 4. 對標比較 | IBKR `000660`（KRX）+ Forex `USDKRW`；比較 KRW／USD 1x 與 2x ROC |
| 5. 跟蹤結論 | **NAV 更貼 660 KRW 2x**（非 USD 2x） |
| 6. 招股書核對 | `2026071500705_c.pdf` Appendix 23：KRX／KRW／每日 2x |
| 7. Synthetic NAV | 官方 NAV 錨點 + 660 KRW 2x → 即時／分鐘溢折 |
| 8. EOD 驗證 | Synthetic vs 官方 NAV（IBKR）MAE ≈ **0.76%** |
| 9. 分鐘圖 | Plotly：premium、Syn NAV vs 市價、差額 bar、開收市線 |
| 10. 行情 cache | IBKR 1m 本地 cache（`data/cache/ibkr/`） |
| 11. iNAV 對照 | Timescale CSOP iNAV vs Syn；再同 **官方日終 NAV** 比誤差 |

---

## Notion 筆記

| 頁面 | 內容 |
|------|------|
| [Reference Material](https://app.notion.com/p/polaris-lab/Reference-Metarial-3a1b5ff3ac2e804e801acc82fa20cbef) | 官方 NAV 表、CSOP xlsx／招股書 PDF |
| [Synthetic NAV Analysis](https://app.notion.com/p/polaris-lab/Synthetic-NAV-Analysis-3a1b5ff3ac2e80beb78ace5c6ff082ca) | Syn NAV 公式、EOD 驗證、7/6 outlier |
| [Hedge Size Analysis](https://app.notion.com/p/polaris-lab/Hedge-Size-Analysis-3a2b5ff3ac2e8051b1c4fdbaaf3d41e9) | Long 7709 + short 660／Binance 正確對沖名義 |

## 相關連結

| 連結 | 用途 |
|------|------|
| [HKEX Listed Company Information Title Search](https://www1.hkexnews.hk/search/titlesearch.xhtml) | 港交所上市文件標題搜尋（公告／招股書等） |
| `uv run python fetch_hkex_xlsx.py` | 由 Title Search 拉 7709 每日交易資料 `*_c.xlsx` → `csv/` |

---

## 快速開始

需要 [uv](https://github.com/astral-sh/uv)、Python ≥ 3.11，以及已開 API 的 **TWS／IB Gateway**。

```bash
uv sync
```

CSOP 日報可手動放入 `csv/`，或用 HKEXnews 自動下載：

```bash
# 預設：今日往前 45 日；已存在嘅檔會 skip
uv run python fetch_hkex_xlsx.py

# 指定區間／只列出連結
uv run python fetch_hkex_xlsx.py --from 2026-06-01 --to 2026-07-20
uv run python fetch_hkex_xlsx.py --dry-run
```

### 0. 確認 IBKR 連線

```bash
uv run python market_data.py --ping-ibkr
```

### 1. 歷史 NAV 對照表

```bash
uv run python read_7709_nav.py
```

- 輸入：`csv/*.xlsx`
- 輸出：終端表、`logs/7709_nav_table.csv`、`logs/7709_nav.log`
- 日線 660／USD/KRW 由 IBKR 拉取（需 TWS）

```bash
uv run python read_7709_nav.py \
  --csv-dir ./csv \
  --log-dir ./logs \
  --output-csv ./logs/7709_nav_table.csv \
  --underlying-ticker 000660.KS \
  --fx-ticker USDKRW
```

### 2. 即時溢價（Synthetic NAV）

```bash
# 預設：用 KRX 660 KRW 計 Syn NAV
uv run python live_premium.py

# 改用 Binance SKHYNIXUSDT 回報作信號（錨點仍係官方 NAV 日、perp @ KRX close）
uv run python live_premium.py --signal binance

uv run python live_premium.py --validate   # EOD 歷史驗證（只支援 --signal krw）
```

### 3. 分鐘溢／折圖

```bash
# 拉最近 14 日 1m 並 cache（IBKR 660）
uv run python market_data.py --period 14d --refresh

# 畫圖（預設 KRW 信號）
uv run python plot_minute_premium.py --period 14d
open logs/7709_minute_premium.html

# Binance 信號（會 cache 到 data/cache/binance/）
uv run python plot_minute_premium.py --period 14d --signal binance --refresh-binance
open logs/7709_minute_premium_binance.html
```

### 4. CSOP iNAV vs Synthetic vs 官方 NAV

需 Doppler（`DATABASE_URL_TSDB_MARKET`）讀 Timescale `etf_inav_snapshots`（symbol `HK.7709`）：

```bash
# 有 TWS：拉最新 1m
doppler run -- uv run python compare_inav_synthetic.py --period 21d

# TWS 唔開：用本地 1m cache + logs/7709_nav_table.csv 嘅 660 收市
doppler run -- uv run python compare_inav_synthetic.py --cache-only --period 21d
```

腳本結尾會印可複製嘅 `open …` 指令。輸出：

| 檔案 | 內容 |
|------|------|
| `logs/7709_inav_vs_synthetic.csv` | 分鐘對齊：Syn、iNAV、差、premium |
| `logs/7709_inav_vs_official_daily.csv` | **EOD**：官方 NAV vs Syn vs iNAV 誤差 |
| `logs/7709_inav_vs_synthetic.html` | 分鐘圖 + 官方黑菱形 + 每日 \|error\| 棒形圖 |

**EOD 對照方法：** 每日開市時段最後一根 Syn／iNAV，對齊當日 xlsx 官方 NAV。Syn = 前一日官方 NAV × (1 + 2 × 當日 660 KRW 變動)（同 `live_premium.py --validate`）。

**近期樣本（約 14 日，cache-only 21d）：**

| 指標 | Syn vs 官方 | iNAV vs 官方 |
|------|-------------|--------------|
| MAE | **~0.72%** | ~1.64% |
| 較近日數 | **~10 / 14** | ~4 / 14 |

分鐘級 Syn↔iNAV：corr ≈ 0.999，MAE ≈ 1.3%（Syn 平均略高 ~1%）。相對官方日終 NAV，**Synthetic 整體跟蹤誤差細過 CSOP iNAV**；極端日（如 7/2、7/6）iNAV 偶爾更貼。

---

## 行情（IBKR only）

| 邏輯 ticker | IB 合約 |
|-------------|---------|
| `7709.HK` | Stock `7709` SEHK／HKD |
| `000660.KS` | Stock `000660` KRX／KRW |
| `USDKRW` | Forex `USDKRW` IDEALPRO（MIDPOINT） |

**本地 cache（gitignore）：**

```
data/cache/ibkr/7709.HK_1m_14d.csv
data/cache/ibkr/000660.KS_1m_14d.csv
```

1m 按日分段請求（約每段 sleep 11s）以避免 pacing；拉 14 日會要幾分鐘。

### IBKR／TWS 設定

1. 開 **Trader Workstation**，登入 live（或紙上）
2. **Edit / File → Global Configuration → API → Settings**
   - ✅ Enable ActiveX and Socket Clients
   - Socket port：**7496**（live，專案預設）／**7497**（紙上）
   - ✅ Allow connections from localhost only（或 Trusted IPs 含 `127.0.0.1`）
3. Apply → OK；若彈 incoming connection → Allow
4. 已訂閱 **Hong Kong**、**Korea** 股票行情；USD/KRW 需有 Forex／IDEALPRO（或相應）權限
5. 可選複製 `.env.example` → `.env`：

```bash
IBKR_HOST=127.0.0.1
IBKR_PORT=7496
IBKR_CLIENT_ID=77
```

**注意：** `--period 7d` 只會由「今日」往回 7 日；要更早資料請加大 period（例如 `14d`／`21d`／`30d`）。

---

## 分鐘圖讀法

輸出：`logs/7709_minute_premium.html`（四幅圖）

| 圖 | 內容 |
|----|------|
| 1 | 分鐘 premium（%）+ xlsx 官方溢／折黑點 |
| 2 | Synthetic NAV vs 7709 市價；◆ = xlsx 官方 NAV |
| 3 | Bar：`市價 − Synthetic NAV`（HKD） |
| 4 | 7709 價格 |

- **只顯示至少一方開市**（KRX 及／或 HKEX；含港股收市競價至約 16:10）
- 隔夜／週末從 x 軸剔走；綠虛線 = KRX 開收，藍虛線 = HKEX 開收
- KRX 收市後，660 用 **IBKR 日線收市** snap（EOD 先同 `--validate` 對齊）
- 15:59 連續交易尾 ≠ 官方日收；港股日收多在競價（約 16:08）

### Premium 公式

```text
Synthetic NAV = 前一交易日官方 NAV
              × (1 + 2 × (660現價 − 660錨點收市) / 660錨點收市)

Minute / live premium (%) = (7709市價 − Synthetic NAV) / Synthetic NAV × 100

xlsx 官方溢/折 (%) = (7709收市 − 當日官方 NAV) / 當日官方 NAV × 100
```

紅線跟 Synthetic；黑點跟官方 NAV。兩者通常接近（約 1% 內），假期／高波動日可差較大。

---

## 目錄結構

```
7709-analysis/
├── read_7709_nav.py          # 日終 NAV 表 + IBKR 對標
├── fetch_hkex_xlsx.py        # 由 HKEXnews 拉 CSOP 每日 xlsx → csv/
├── live_premium.py           # 即時 Synthetic NAV / EOD 驗證（--signal krw|binance）
├── binance_data.py           # Binance SKHYNIXUSDT public REST（Syn 信號）
├── compare_inav_synthetic.py # CSOP iNAV (DB) vs Syn vs 官方 NAV
├── db.py                     # Timescale URL clean + connect
├── plot_minute_premium.py    # 分鐘溢折 Plotly HTML（--signal krw|binance）
├── market_data.py            # IBKR 1m／日線／FX + cache
├── pyproject.toml            # uv；openpyxl、plotly、ib_insync、psycopg…
├── .env.example              # IBKR_HOST / PORT / CLIENT_ID
├── csv/                      # CSOP 每日 xlsx
├── data/cache/ibkr/          # 1m cache（gitignore）
├── logs/
│   ├── 7709_nav_table.csv
│   ├── 7709_nav.log
│   ├── 7709_minute_premium.html
│   ├── 7709_inav_vs_synthetic.csv
│   ├── 7709_inav_vs_synthetic.html
│   └── 7709_inav_vs_official_daily.csv
└── 2026071500705_c.pdf       # 章程（Appendix 23 = 7709）
```

---

## 資料來源

| 來源 | 用途 |
|------|------|
| `csv/*.xlsx`（手動或 `fetch_hkex_xlsx.py`） | 官方 NAV、設單位、AUM、溢／折 |
| [HKEXnews Title Search](https://www1.hkexnews.hk/search/titlesearch.xhtml) | 7709 槓桿及反向產品交易資料 xlsx |
| IBKR TWS（SEHK 7709、KRX 000660、Forex USDKRW） | 日線對標、1m、即時、匯率 |
| Timescale `etf_inav_snapshots`（Doppler `DATABASE_URL_TSDB_MARKET`） | CSOP iNAV 歷史（`HK.7709`） |
| `2026071500705_c.pdf` | 產品規格、重置、iNAV |

### xlsx 欄位（摘要）

發行商、產品名、代號、日期、每單位 NAV（HKD）、設單位 NAV／現金（USD）、已發行單位、AUM、溢價／折讓 %。

附註：溢／折 = 收市價與每單位 NAV 之差；HKD NAV = USD NAV × Reuters 香港下午 3 時匯率。

---

## `read_7709_nav.py` 輸出欄

| 欄位 | 含義 |
|------|------|
| 日期 | 報告交易日 |
| NAV/單位 (HKD) | 官方每單位 NAV |
| NAV ROC (%) | 相對前一報告日 |
| 660收(KRW) / 660收(USD) / USD/KRW | 對標與匯率 |
| 660 ROC (%) / 660 KRW 2x (%) | 韓圜回報及 2x |
| 660 USD ROC (%) / 660 USD 2x (%) | 美元回報及 2x |
| 差異 (%) | NAV ROC − 660 USD 2x（歷史表；結論上 KRW 2x 更貼） |
| 設NAV / 設現金 / 已發行單位 / AUM | 發行與規模 |
| 溢/折 (%) | xlsx 官方 |

---

## 方法與結論

### NAV 跟 KRW 定 USD？

| 基準 | MAE | 相關 | 較貼近日數 |
|------|-----|------|------------|
| 660 KRW 2x | **~0.91%** | ~0.998 | **23/30** |
| 660 USD 2x | ~1.47% | ~0.994 | 7/30 |

**官方日終 NAV 更貼 660 韓圜 2x。** 章程亦寫明 KRX／KRW 標的、每日重置。

### Synthetic NAV

EOD 驗證（`live_premium.py --validate`，IBKR 日線）：

| 指標 | MAE |
|------|-----|
| Synthetic vs 官方 NAV | **~0.76%** |
| 模型溢折 vs xlsx | ~0.77% |

多數日 ±0.5–1.5%；劇烈日可達約 ±3%（例如 2026-07-06）。

### CSOP iNAV vs Synthetic vs 官方

| 比較 | 結果（約 14 日樣本） |
|------|----------------------|
| 分鐘 Syn ↔ iNAV | corr ≈ 0.999；MAE ≈ 1.3% |
| EOD Syn vs 官方 | MAE ≈ **0.72%**（較貼） |
| EOD iNAV vs 官方 | MAE ≈ 1.64% |

做 live premium／折讓訊號時，**優先用 Synthetic NAV**（官方錨點 + 660 KRW 2x）；iNAV 可作交叉檢查，但對官方日終偏差通常更大。

### 實務觀察（例子）

- **韓休港開**（如 2026-07-17 憲法日）：NAV 凍結、7709 仍交易 → 可出現大幅折讓（xlsx ≈ −23%），屬假期錯位，唔等於 660 當日真跌。
- 港股 15:59 ≠ 日收；日收多在收市競價（約 16:08）。
- **7/6** 等 outlier：官方 NAV 可明顯跑輸機械 2×；詳見 [Synthetic NAV Analysis](https://app.notion.com/p/polaris-lab/Synthetic-NAV-Analysis-3a1b5ff3ac2e80beb78ace5c6ff082ca)。
- 日內對沖 sizing：詳見 [Hedge Size Analysis](https://app.notion.com/p/polaris-lab/Hedge-Size-Analysis-3a2b5ff3ac2e8051b1c4fdbaaf3d41e9)。

---

## 已知限制

1. 多數行情指令要 TWS／Gateway 開住 + API + 相應 market data（`--cache-only` 可跳過 TWS，用本地 1m + NAV CSV）。
2. 歷史表「差異 (%)」仍用 USD 2x；實務跟蹤以 KRW 2x 為準。
3. 模型係純 2× 機械回報，未扣費用、未完整處理所有假期日曆。
4. xlsx 溢／折係 EOD，唔係即時。
5. IBKR 1m 分段拉較慢（pacing）。
6. Forex `USDKRW` 要有 IDEALPRO／外匯行情權限，否則 USD 欄會缺。
7. iNAV 對照要 Doppler／Timescale；Prisma 風格 URL query（如 `connection_limit`）會由 `db.py` 清走先畀 psycopg 用。

---

## 依賴

見 `pyproject.toml`（`uv sync`）：

- `openpyxl` — CSOP xlsx
- `plotly` / `matplotlib` — 圖
- `ib_insync` — IBKR TWS
- `psycopg[binary]` — Timescale iNAV（`compare_inav_synthetic.py`）

套件管理用 **uv**（唔用 npm）。

---

## 常用指令

```bash
uv sync

# 確認 TWS API
uv run python market_data.py --ping-ibkr

# 日終 NAV 表（IBKR 日線）
uv run python read_7709_nav.py

# Live / 驗證
uv run python live_premium.py
uv run python live_premium.py --signal binance
uv run python live_premium.py --validate

# IBKR 14 日 1m + 圖
uv run python market_data.py --period 14d --refresh
uv run python plot_minute_premium.py --period 14d
uv run python plot_minute_premium.py --period 14d --signal binance
open logs/7709_minute_premium.html
open logs/7709_minute_premium_binance.html

# iNAV vs Syn vs 官方（需 Doppler）
doppler run -- uv run python compare_inav_synthetic.py --cache-only --period 21d
open logs/7709_inav_vs_synthetic.html
open logs/7709_inav_vs_official_daily.csv
```
