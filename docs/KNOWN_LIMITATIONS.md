# Known Limitations

- Yahoo Finance is unofficial and may be delayed, blocked or rate-limited.
- No synthetic prices or prediction metrics are generated when source data is unavailable.
- SHAP and XGBoost are optional; native or simpler fallbacks remain available.
- Conformal intervals are residual-based estimates, not guarantees.
- AI outputs are educational and are not personalized financial advice.
- Stop-loss and target values may fail to execute at expected prices due to gaps, liquidity or slippage.
- SQLite is local and not a guaranteed cloud persistence service.
- Authentication is a local prototype and has no enterprise identity provider.
- Uploaded files and runtime caches must not be committed.
- Python 3.11 is the deployment target; Python 3.14 is not the recommended first deployment runtime.
