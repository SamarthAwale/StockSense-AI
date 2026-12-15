# StockSense AI

StockSense AI is a beginner-friendly, local-first Indian market research and paper-trading application for NSE and BSE-style instruments. It combines real OHLCV market history, technical indicators, chronological machine-learning evaluation, explainable reports, risk planning and SQLite-backed virtual trading.

It is an academic decision-support prototype, not financial advice or a guarantee of future returns.

## Main features

- Yahoo Finance retrieval with cache and real CSV upload fallbacks
- Technical indicators including SMA, EMA, RSI, MACD, Bollinger Bands and ATR
- Chronological regression and direction models with naive baselines
- Bullish, Bearish and Sideways market-regime detection
- Optional SHAP explanations with transparent native-importance fallback
- Validation-residual prediction intervals
- Historical AI stock reports with entry, stop-loss, targets and position sizing
- CSV and PDF report downloads
- SQLite-backed virtual portfolio with brokerage and slippage
- Walk-forward backtesting
- Rule-based local research assistant

## Screenshots

The repository does not yet include genuine application screenshots. Add approved screenshots to `docs/screenshots/` and update this section after visual verification.

## Technology stack

- Python 3.11
- Streamlit
- Pandas and NumPy
- scikit-learn
- Plotly
- yfinance and Requests
- SQLite
- Joblib
- pytest

XGBoost and SHAP are optional enhancements.

## Architecture

```text
Streamlit app and pages
  -> page-context market loader
  -> Yahoo Finance / uploaded CSV / local cache
  -> OHLCV validation and technical indicators
  -> chronological model workflow
  -> prediction, explanation and risk plan
  -> SQLite paper-trading persistence
```

See [docs/PROJECT_ARCHITECTURE.md](docs/PROJECT_ARCHITECTURE.md), [docs/DATA_FLOW.md](docs/DATA_FLOW.md) and [docs/PROJECT_FILE_GUIDE.md](docs/PROJECT_FILE_GUIDE.md).

## Supported instruments

RELIANCE.NS, TCS.NS, INFY.NS, HDFCBANK.NS, ICICIBANK.NS, TATAMOTORS.NS, SBIN.NS, ITC.NS, WIPRO.NS, ^NSEI and ^NSEBANK.

## Windows installation

Python 3.11 is the deployment-compatible target.

```powershell
cd D:\samarthpractice\StockSense-AI
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Optional enhancements:

```powershell
python -m pip install -r requirements-optional.txt
```

## Configuration

Copy `.env.example` to `.env` for local environment overrides. `APP_ENV`, `DATABASE_PATH`, `DATABASE_URL`, `MARKET_DATA_API_KEY` and `AI_API_KEY` are supported placeholders. Core market functionality does not require paid API keys.

The application reads environment variables first and Streamlit secrets second. Local runtime data defaults to `stocksense.db`.

## Dataset information

The application accepts CSV files with `Date`, `Open`, `High`, `Low`, `Close` and `Volume` columns. Yahoo Finance is unofficial and may be delayed or unavailable. The application never creates synthetic prices or prediction metrics.

## Model methodology

Features are based on information available through each date. Chronological train, validation and test partitions prevent ordinary future leakage. Validation metrics select candidates and test-period metrics remain separate. Report and prediction uncertainty use validation residuals only.

## Database

SQLite persists users, predictions, paper portfolios, holdings, transactions and performance snapshots. It is appropriate for local development and demonstrations. Streamlit Cloud storage is ephemeral unless persistent infrastructure is connected.

## Testing

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m compileall -q modules pages app.py database
python -m pip check
```

## Deployment

Python 3.11 is configured for Streamlit Community Cloud. Push to GitHub, select `app.py` as the entry point and add secrets only if optional integrations are configured.

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

## Known limitations

- Live Yahoo Finance data may fail due to provider or network restrictions.
- Optional SHAP/XGBoost behavior depends on installed packages.
- SQLite is not guaranteed to persist across cloud restarts.
- Predictions and interval estimates can be wrong during changing market conditions.
- The prototype authentication and database are not enterprise identity or persistence solutions.

## Financial disclaimer

StockSense AI provides educational research analysis only. Its predictions, stop-loss, targets and position-sizing values are not personalized financial advice or guaranteed outcomes. Market gaps, slippage and liquidity can change realized results.
