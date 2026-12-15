# Project Audit

## Architecture summary

The application is an existing Streamlit monolith with reusable modules. `app.py` authenticates, builds navigation and loads page functions; `modules/page_context.py` supplies cached and indicator-enriched market data; ML, reports, explainability and trading are separate modules; SQLite persists users and paper-trading records.

## Dependencies

Core dependencies are pinned in `requirements.txt`. SHAP and XGBoost are optional in `requirements-optional.txt`. The deployment target is Python 3.11. The local environment currently uses Python 3.14.4 and can run the project, but 3.11 is the safer Cloud target.

## Baseline validation

- 59 pytest tests passed.
- Python compile check passed.
- `pip check` reported no broken requirements.

## Security and portability

- Centralized environment/Streamlit-secret settings were added.
- `.env.example` contains placeholders only.
- Runtime databases, uploads, caches, secrets and virtual environments are excluded or documented.
- `config.py` uses project-relative paths and optional `DATABASE_PATH`.
- SQLite remains a local/ephemeral design rather than a silent cloud database guarantee.

## Large files

The existing repository contains a roughly 296 MB demonstration MP4 and ZIP archives. Before GitHub publication, review whether the demo video and archives are necessary. ZIP archives may contain stale private or runtime data and should be inspected or excluded.
