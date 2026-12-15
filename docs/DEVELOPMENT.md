# Development

## Windows setup

```powershell
cd D:\samarthpractice\StockSense-AI
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements-dev.txt
python -m streamlit run app.py
```

Python 3.11 is selected for deployment compatibility and reproducible binary dependency support. The development environment is currently Python 3.14.4, but this project does not need or assume 3.14 for deployment.

## Tests

```powershell
python -m pytest -q
python -m compileall -q modules pages app.py database
python -m pip check
```

Optional enhancements:

```powershell
python -m pip install -r requirements-optional.txt
```
