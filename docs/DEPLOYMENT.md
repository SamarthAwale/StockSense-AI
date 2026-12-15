# Deployment

## Streamlit Community Cloud

1. Create a GitHub repository and push the project.
2. Open Streamlit Community Cloud and connect the repository.
3. Select the branch and set `app.py` as the entry point.
4. Set Python runtime to 3.11.
5. Configure optional secrets only if needed.
6. Deploy.

No API key is mandatory for core operation. Yahoo Finance and uploaded CSV data are sufficient. Live data may fail due to provider restrictions.

## Secrets

If secrets are configured, use Streamlit's Secrets UI:

```toml
APP_ENV = "production"
DATABASE_PATH = "/tmp/stocksense.db"
MARKET_DATA_API_KEY = ""
AI_API_KEY = ""
```

Do not commit the secrets file.

## Database

The default SQLite database is suitable for local development and demonstrations. Streamlit Cloud ephemeral storage may reset on restart or redeploy. Uploaded files and SQLite portfolios are therefore not guaranteed to persist. A mounted or external PostgreSQL database would require an adapter and should not silently replace local behavior.
