# Data Flow

## Market data

`selected_symbol`, start date and end date enter `cached_market_data`. An uploaded CSV overrides live retrieval. Otherwise `fetch_yahoo_history` tries Yahoo Finance, uses a fresh cache where appropriate, and loads historical CSV or cache fallbacks according to its validated rules.

The result is cleaned to normalized OHLCV data. Invalid prices, duplicate dates and timezone inconsistencies are removed or reported. No synthetic market prices are generated.

## Indicators and features

`add_indicators` derives moving averages, RSI, MACD, ATR, volatility and volume features. `prepare_supervised_data` creates next-close and direction targets from chronological data. Existing index alignment avoids training on future values.

## Prediction

The model workflow makes chronological train, validation and test partitions, compares regression and direction candidates, and selects validation winners. `next_day_prediction` uses the latest complete feature row. The conformal engine uses validation residuals only for 90%/95%-style intervals.

## Report

`build_stock_report` repeats the selected analysis date and includes only rows available through that date. It calculates historical performance, indicators, a historical model estimate, assessment, support/resistance, ATR-based entry/stop/targets and position sizing.

## Persistence

Predictions, paper trades, holdings, performance and dataset events may be written to the local SQLite database. Cloud restarts may discard an ephemeral SQLite database unless persistent storage is mounted or an external database is configured.
