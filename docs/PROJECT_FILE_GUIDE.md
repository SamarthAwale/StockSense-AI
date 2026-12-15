# Project File Guide

## Root

- `app.py`: Streamlit entry point and navigation.
- `config.py`: portable project paths and settings.
- `README.md`: overview and setup.
- `requirements.txt`: mandatory runtime dependencies.
- `requirements-optional.txt`: CPU-friendly SHAP/XGBoost enhancements.
- `requirements-dev.txt`: development/test dependencies.
- `runtime.txt`: requested Python 3.11 runtime.
- `.env.example`: placeholder environment variable names.

## Directories

- `pages/`: Streamlit page renderers.
- `modules/`: market data, feature engineering, models, reports, explainability and trading logic.
- `database/`: SQLite initialization and persistence.
- `tests/`: pytest unit and integration coverage.
- `data/cache/`: generated date-range cache CSVs.
- `data/historical/`: cleaned local datasets.
- `data/uploads/`: runtime uploaded files or CSV bytes; do not publish private uploads.
- `assets/`: logos and icons.
- `docs/`: architecture, deployment and operational documentation.
- `models/`: optional runtime model artifacts.
- `backups/`: historical project snapshots retained for reference.
