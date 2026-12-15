# Feature Verification Report

Baseline verification performed against the existing pytest suite: 59 tests passed. `compileall` passed and `pip check` found no broken requirements.

| Feature | Status | Notes |
|---|---|---|
| Authentication | Working | PBKDF2-SHA256, SQLite users, registration and login. |
| Executive Dashboard | Working | Real historical OHLCV, portfolio snapshot and paper-order widget. |
| Market Overview | Working | Real data and live/fallback metadata. |
| Stock Explorer | Working | Dataset-driven historical indicators and comparisons. |
| AI Prediction | Working, external data dependent | Chronological model workflow; requires 80+ clean rows. |
| Explainable AI report | Working | Historical report, assessment, plan, CSV/PDF export. |
| SHAP explanations | Partially working | Native importance fallback is implemented. |
| Virtual Trading | Working | SQLite holdings, cash, fees and P&L. |
| Backtesting | Working | Walk-forward strategies and configurable costs. |
| Research Assistant | Working | Rule-based, no fabricated market values. |
| Yahoo Finance | Requires external service | Falls back to cache/historical/upload; no live guarantee. |
| XGBoost | Optional | Core workflow remains usable without it. |
| News or sentiment page | Not present | Not reintroduced by scope. |
| Model drift page | Not present | Not reintroduced by scope. |
