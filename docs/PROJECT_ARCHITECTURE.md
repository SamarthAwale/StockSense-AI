# Project Architecture

## System overview

StockSense AI is a Streamlit multipage application. Streamlit executes `app.py` for each rerun, authenticates the browser session, and dispatches to a selected page renderer. Page renderers consume shared market data and reusable modules.

```mermaid
flowchart TD
    U[User] --> A[Streamlit app.py]
    A --> AU[Authentication]
    AU --> NAV[Page navigation]
    NAV --> PC[page_context]
    PC --> DC[data_collection]
    DC --> YF[Yahoo Finance]
    DC --> CSV[Uploaded CSV]
    DC --> CACHE[Local cache and historical CSV]
    PC --> IND[indicators]
    IND --> MW[model_workflow]
    MW --> PRED[Regression and direction models]
    PRED --> CONF[Conformal intervals]
    IND --> REPORT[stock_report]
    REPORT --> RISK[risk_management]
    RISK --> UI[Streamlit pages]
    DB[SQLite DatabaseManager] <--> VT[virtual_trading]
    VT --> UI
    BT[backtesting] --> UI
    EX[explainable_ai] --> UI
```

## Responsibilities

- `app.py`: startup, authentication gate, navigation, sidebar state and page orchestration.
- `config.py`: project-relative paths and centralized environment/Streamlit-secret settings.
- `modules/data_collection.py`: Yahoo retrieval, CSV loading, cleaning, caching and historical storage.
- `modules/page_context.py`: cached market loading and beginner/advanced state.
- `modules/indicators.py`: lag-safe technical indicators.
- `modules/preprocessing.py`: chronological supervised feature/target preparation.
- `modules/model_workflow.py`: model comparison and chronological splits.
- `modules/confidence_engine.py`: validation-residual uncertainty intervals.
- `modules/explainable_ai.py`: signed feature or native-importance explanations.
- `modules/stock_report.py`: historical, reproducible report assembly.
- `modules/risk_management.py`: trade-plan and position-sizing calculations.
- `modules/report_export.py`: CSV and dependency-light PDF exports.
- `database/db_manager.py`: schema initialization and local SQLite persistence.
- `modules/virtual_trading.py`: paper portfolio execution and P&L.
- `modules/backtesting.py`: walk-forward strategy evaluation.

## Data flow

1. The selected instrument and dates are read from Streamlit session state.
2. Uploaded CSV takes precedence; otherwise Yahoo Finance is queried.
3. OHLCV values are cleaned and invalid rows are removed.
4. Technical indicators are added.
5. Features and targets are chronological and leakage-safe.
6. Models are trained on train/validation/test partitions.
7. Prediction, intervals, assessment and risk plans are rendered.
8. Paper trades and dataset events are written to SQLite.

## Authentication

Authentication uses PBKDF2-SHA256 password hashes and per-user salts in SQLite. Passwords are never stored in plaintext. The Streamlit session flag controls navigation. This is a prototype authentication layer, not an enterprise identity system.

## Database relationships

SQLite tables cover users, predictions, generic transactions, dataset events, connection tests, paper portfolios, holdings, portfolio transactions and performance snapshots. The portfolio tables are related by `portfolio_id`.
