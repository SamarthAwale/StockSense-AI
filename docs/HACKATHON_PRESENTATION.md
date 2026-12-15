# StockSense AI presentation outline

## Problem

Retail researchers need historical market context, transparent model outputs, uncertainty and paper-trading workflows in one local tool.

## Solution

StockSense AI combines real historical data, technical features, chronological model evaluation, market regimes, explainability, prediction intervals, backtesting and virtual trading in a Streamlit dashboard.

## Demonstration flow

1. Executive Dashboard and Market Overview
2. AI Stock Prediction and chronological evaluation
3. Explainable AI feature contributions
4. Prediction intervals and uncertainty
5. Virtual Trading portfolio and transaction costs
6. Backtesting strategy comparison
7. Research Assistant responses grounded in available application data

## Architecture

Historical data and CSV fallback feed cleaning, indicators and supervised features. Models and validation feed prediction, confidence, explainability and backtesting. SQLite stores authentication, predictions, paper trades, portfolios and dataset events.

## Limitations

Yahoo Finance is unofficial and may be unavailable or delayed. The application uses real data or explicit unavailable states and does not fabricate prices or evaluation metrics. This is an academic decision-support prototype and not financial advice.
