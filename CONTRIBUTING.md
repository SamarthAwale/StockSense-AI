# Contributing

## Setup

```powershell
cd D:\samarthpractice\StockSense-AI
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
pip install -r requirements-dev.txt
```

## Validation

```powershell
python -m pytest -q
python -m compileall -q modules pages app.py database
python -m pip check
python -m streamlit run app.py
```

Keep predictions and reports reproducible, do not fabricate market data, and label educational trade plans as such. Add focused tests for behavior changes.
