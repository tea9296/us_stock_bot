# us_stock_bot

每天台灣時間 07:30 左右把美股 watchlist 的現價、漲跌幅、盤前/盤後價格推到你的 LINE。
可以在 LINE 對話視窗用「加 NVDA」、「刪 TSLA」、「list」直接管理清單。

## 架構

```
Vercel Cron (23:30 UTC = 07:30 TW)
        ↓
   /api/cron.py  ──▶ Notion (讀 watchlist)
                ──▶ Yahoo Finance chart API (平行抓 15 個 workers)
                ──▶ SqueezeMetrics CSV (GEX)
                ──▶ LINE Messaging API (push)

LINE 訊息進來
        ↓
  /api/webhook.py ──▶ parser → Notion (加/刪/查)
                  ──▶ LINE reply
```

- 排程 + Webhook 都跑在 Vercel 同一個專案，免費版 Hobby 可滿足。
- Stock 資料直接打 Yahoo `chart/v8` 端點，不需要 yfinance 整包（含 pandas）依賴。
- 資料儲存用 Notion database（你可以直接在 Notion 上手動編輯，Bot 看得到變更）。

## 第一次使用

請看 [SETUP.md](./SETUP.md)。

## 檔案結構

```
us_stock_bot/
├── api/
│   ├── cron.py          # 每天 7:30am 觸發的 handler
│   └── webhook.py       # LINE webhook
├── lib/
│   ├── config.py        # 讀環境變數
│   ├── notion_db.py     # Notion API wrapper
│   ├── stock.py         # Yahoo chart API + ThreadPool
│   ├── regime.py        # 大盤波動燈號 (VIX + GEX)
│   ├── line_api.py      # LINE push/reply + 簽章驗證
│   ├── parser.py        # 解析「加 NVDA」這類指令
│   └── formatter.py     # 訊息格式化
├── scripts/
│   └── seed_watchlist.py  # 一次匯入初始股票清單
├── tests/
│   ├── test_local.py    # 跑 fetcher + formatter (不需要 LINE/Notion)
│   ├── test_parser.py   # 解析器 sanity test
│   └── test_regime.py   # 波動燈號測試 (不需要網路)
├── vercel.json
├── requirements.txt
└── .env.example
```

## 大盤波動燈號

每天清單最上面會顯示燈號。它預測的是**波動大小，不是漲跌方向**，🔴 代表縮小部位，不是賣出。

| 燈號 | 條件 | S&P 500 隔天漲跌逾 2% 機率 | 等風險部位 |
|---|---|---|---|
| 🟢 平靜 | VIX < 20，且 GEX 為正 | 約 2% | 照常 |
| 🟡 留意 | VIX 20–30，或 GEX 為負 | 約 9% | 約 6 成 |
| 🔴 高波動 | VIX ≥ 30，或 VIX ≥ 20 且 GEX 為負 | 約 27% | 約 3 成 |

- 機率與部位是 S&P 500 在 2018–2026 的歷史回測，不保證未來。
- GEX 檔案約在紐約時間 18:00 更新（台灣冬令 07:00、夏令 06:00），推播排在之後。萬一還沒更新，會用前一個交易日的值，回測結果幾乎相同。訊息括號內是資料日期。
- GEX 抓不到或超過 7 天沒更新時，只用 VIX 判斷；VIX 也抓不到時不給燈號，清單照常推送。

## 本地測試

```bash
# 1) 抓股價測試 — 完全不需要 LINE / Notion token
pip install requests
python tests/test_local.py

# 2) 指令解析測試
python tests/test_parser.py

# 波動燈號測試
python tests/test_regime.py

# 3) 整合測試（需要設好 .env）
pip install python-dotenv
python scripts/seed_watchlist.py
```
