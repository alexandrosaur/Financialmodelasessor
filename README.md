# Quant Dashboard

A retrospective equity research & backtesting tool. Plot stock prices, overlay multiple tickers, explore any combination of raw/derived/fundamental metrics, and build custom formulas — all from the browser.

Built with **FastAPI** (backend) + **React + Chart.js** (frontend), deployed as a single web service on Render.

---

## Features

| Tab | What it does |
|---|---|
| **Single Stock** | Chart one ticker's OHLC/Adj Close with date range picker (e.g. 2010–2020). |
| **Compare** | Overlay multiple stocks' closing prices. Lines are colour-coded; hover one to highlight it while the rest dim. Toggle via legend. |
| **Explore** | Pick any combination of 30+ metrics — price, volume, returns, volatility, moving averages, RSI, P/E, EPS, market cap, etc. — and plot them on a multi-axis chart. |
| **Formula** | Visually build a custom expression from fields and operators (no code execution). Examples: `close / forward_eps` for forward P/E over time, `volume * close` for daily turnover, `(high + low) / 2` for the midpoint. |

### Data source

All market data comes from [yfinance](https://github.com/ranaroussi/yfinance) (Yahoo Finance). This means:

- **Free, no API key required.**
- Rate-limited by Yahoo — rapid repeated requests may be throttled.
- Fundamental fields (market cap, P/E, EPS, sector, etc.) are **current** values, not historical. They are broadcast across all dates in the series for charting purposes.
- Data quality and availability depend on Yahoo's feeds. Some international tickers may have limited history.

---

## Local development

### Prerequisites

- Python 3.12+
- Node.js 18+
- npm

### 1. Backend

```bash
# Create & activate a virtual environment
python3.12 -m venv venv
source venv/bin/activate      # macOS/Linux
# venv\Scripts\activate       # Windows

# Install Python dependencies
pip install -r backend/requirements.txt

# Start the API server (port 8000)
cd backend
python -m app.main
# or: uvicorn app.main:app --reload --port 8000
```

### 2. Frontend

```bash
# In a separate terminal
cd frontend
npm install
npm start          # dev server on port 3000 with hot reload
```

The webpack dev server proxies `/api` requests to `http://localhost:8000`, so you can open http://localhost:3000 and use the full app.

### 3. Tests

```bash
cd backend
python -m pytest tests/ -v
```

40 tests covering the formula evaluator (parser, AST evaluation, error handling) and API endpoints (validation, response shapes, error codes).

---

## Deploy to Render

The repo includes a `render.yaml` Blueprint for a **single web service** (FastAPI serves both the API and the built React frontend).

### Quick deploy

1. Push this repo to GitHub.
2. Go to [Render Dashboard](https://dashboard.render.com) → **New** → **Blueprint**.
3. Select your repo. Render reads `render.yaml` and creates one service.
4. Deploy. The build step installs Python deps and builds the frontend; the start step runs uvicorn.

### What Render does

| Phase | Command |
|---|---|
| Build | `pip install -r backend/requirements.txt && cd frontend && npm install && npm run build` |
| Start | `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT` |

### Environment variables (set in Render dashboard)

| Variable | Default | Description |
|---|---|---|
| `PYTHON_VERSION` | `3.12.3` | Python runtime version |
| `FRONTEND_DIST` | `frontend/dist` | Path to built frontend relative to repo root |
| `ALLOWED_ORIGINS` | `*` | CORS origins (set to your URL if needed; `*` is fine for same-origin) |
| `FINANCE_DB_PATH` | `/tmp/financial.db` | SQLite path (search history is ephemeral on free tier) |

> **Note:** On Render's free tier the filesystem is ephemeral — the SQLite database resets on every deploy. Search history is the only thing stored in the DB, so this is not a problem for the research features.

---

## Project structure

```
financial-dashboard/
├── render.yaml                  # Render Blueprint (deploy config)
├── backend/
│   ├── requirements.txt         # Python dependencies
│   ├── app/
│   │   ├── main.py              # FastAPI app: routes, CORS, static serving
│   │   ├── database.py          # SQLAlchemy / SQLite setup
│   │   ├── models.py            # ORM model (search history only)
│   │   ├── services.py          # yfinance wrapper + derived metrics
│   │   ├── evaluator.py         # Safe formula AST parser & evaluator
│   │   └── metrics_catalog.py   # Field definitions for UI dropdowns
│   ├── data/                    # SQLite database (gitignored)
│   └── tests/
│       ├── test_evaluator.py    # 28 tests: parser, evaluator, edge cases
│       └── test_api.py          # 12 tests: API validation & response shapes
├── frontend/
│   ├── package.json
│   ├── webpack.config.js        # Dev server with /api proxy
│   ├── tsconfig.json
│   ├── public/index.html
│   └── src/
│       ├── index.tsx
│       ├── App.tsx              # Tab navigation shell
│       ├── styles.css           # Global dark theme
│       ├── types.ts             # Shared TypeScript interfaces
│       ├── services/api.ts      # Fetch-based API client
│       └── components/
│           ├── Chart.tsx          # Reusable Chart.js line chart (hover highlight)
│           ├── DateRangePicker.tsx
│           ├── MultiStockInput.tsx
│           ├── SingleStockTab.tsx
│           ├── CompareTab.tsx
│           ├── ExploreTab.tsx
│           └── FormulaTab.tsx
└── README.md
```

---

## Formula builder — how it works

The formula tab sends a list of typed tokens to the backend:

```json
[
  {"type": "field", "value": "close"},
  {"type": "op",   "value": "/"},
  {"type": "field", "value": "forward_eps"}
]
```

The backend parses this into a safe AST (abstract syntax tree) using recursive descent, then evaluates it against the stock's daily series. **No `eval()` or `exec()`** is used — the evaluator only understands field lookups, numeric literals, and `+ - * /` with standard precedence.

Supported operators: `+`, `-`, `*`, `/`, unary `-`, parentheses.

Any field from the Explore tab's catalog can be used in a formula: price fields, volume, returns, moving averages, RSI, fundamentals, etc.

---

## License

This project is for personal research and educational purposes. Market data is sourced from Yahoo Finance via yfinance; respect their terms of service.
