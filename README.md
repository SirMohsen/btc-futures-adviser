# BTC/USDT Futures Adviser

A read-only Django dashboard that retrieves public Binance USD-M perpetual data with CCXT, calculates RSI/EMA/ATR, derives a basic advisory signal, and logs saved snapshots to SQLite. It does not submit orders or require exchange API credentials.

## Setup

Requires Python 3.11 or newer. To recreate the project skeleton from scratch:

```bash
mkdir btc_futures_adviser
cd btc_futures_adviser
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install "Django>=5.0,<6.0" "ccxt>=4.4,<5.0" "pandas>=2.1,<3.0" "ta>=0.11,<1.0"
django-admin startproject config .
python manage.py startapp adviser
```

For this supplied checkout, run setup from its directory instead:

```bash
cd btc_futures_adviser
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open <http://127.0.0.1:8000/>. Public market data requires internet access. The dashboard refreshes its current timeframe every 60 seconds; choose `15m`, `1h`, or `4h` to change it. Tailwind CSS and HTMX are loaded from their public CDNs.

## Signal engine and tests

Run the app tests with:

```bash
python manage.py test adviser
```

The engine is in `adviser/services/analyzer.py`; call `analyze_market("1h")` for a current `Analysis` snapshot. To inspect it interactively:

```bash
python manage.py shell
```

```python
from adviser.services.analyzer import analyze_market
print(analyze_market("1h"))
```

Signal rules use the latest mark (or last-traded price fallback), EMA20/EMA50, and RSI14. Stops use 1.5 ATR and targets 3 ATR from entry. The leverage field is a simple 1%-of-equity stop-distance heuristic, capped at 10x; it is not individualized risk sizing. Funding rates returned by CCXT are stored as decimal fractions and shown as percentages. A funding rate at or above ±0.1% triggers a crowding warning.

## Important

This software is educational, not financial advice. Futures and leverage can cause rapid losses. The signal logic is deliberately basic and has not been validated as a profitable strategy.
