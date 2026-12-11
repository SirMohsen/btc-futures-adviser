from dataclasses import dataclass
from math import floor

import ccxt
import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import EMAIndicator
from ta.volatility import AverageTrueRange


TIMEFRAMES = ("15m", "1h", "4h")
SYMBOL = "BTC/USDT:USDT"
FUNDING_EXTREME_THRESHOLD = 0.001


class MarketDataError(RuntimeError):
    """Raised when an exchange cannot provide a usable market snapshot."""


@dataclass(frozen=True)
class Analysis:
    timeframe: str
    symbol: str
    mark_price: float
    change_24h: float | None
    funding_rate: float
    signal_type: str
    entry_price: float | None
    stop_loss: float | None
    take_profit: float | None
    rsi: float
    ema_20: float
    ema_50: float
    atr: float
    max_leverage: int | None
    funding_warning: str | None
    notes: str

    @property
    def funding_rate_percent(self) -> float:
        return self.funding_rate * 100


def _exchange():
    return ccxt.binanceusdm({"enableRateLimit": True, "timeout": 15000})


def analyze_market(timeframe: str = "1h") -> Analysis:
    """Fetch public Binance USD-M futures data and derive an advisory signal."""
    if timeframe not in TIMEFRAMES:
        raise ValueError(f"Unsupported timeframe: {timeframe}")

    exchange = _exchange()
    try:
        candles = exchange.fetch_ohlcv(SYMBOL, timeframe=timeframe, limit=100)
        ticker = exchange.fetch_ticker(SYMBOL)
        funding = exchange.fetch_funding_rate(SYMBOL)
    except (ccxt.BaseError, KeyError, TypeError) as exc:
        raise MarketDataError(f"Exchange data is temporarily unavailable: {exc}") from exc

    if not candles or len(candles) < 50:
        raise MarketDataError("The exchange returned too few candles to calculate indicators.")

    frame = pd.DataFrame(candles, columns=("timestamp", "open", "high", "low", "close", "volume"))
    try:
        frame["ema_20"] = EMAIndicator(frame["close"], window=20).ema_indicator()
        frame["ema_50"] = EMAIndicator(frame["close"], window=50).ema_indicator()
        frame["rsi"] = RSIIndicator(frame["close"], window=14).rsi()
        frame["atr"] = AverageTrueRange(
            frame["high"], frame["low"], frame["close"], window=14
        ).average_true_range()
        latest = frame.iloc[-1]
        ticker_info = ticker.get("info") or {}
        price = float(
            ticker.get("mark") or ticker_info.get("markPrice") or ticker.get("last") or 0
        )
        rsi, ema_20, ema_50, atr = (
            float(latest["rsi"]),
            float(latest["ema_20"]),
            float(latest["ema_50"]),
            float(latest["atr"]),
        )
        raw_funding_rate = funding.get("fundingRate")
        if raw_funding_rate is None:
            raise MarketDataError("The exchange did not return a current funding rate.")
        funding_rate = float(raw_funding_rate)
    except MarketDataError:
        raise
    except (ValueError, TypeError, KeyError, IndexError) as exc:
        raise MarketDataError("Exchange data could not be converted into usable indicators.") from exc

    if price <= 0 or atr <= 0 or not all(pd.notna(v) for v in (rsi, ema_20, ema_50, atr)):
        raise MarketDataError("The exchange returned invalid price or indicator values.")

    if price > ema_50 and ema_20 > ema_50 and 40 <= rsi <= 65:
        signal_type = "LONG"
    elif price < ema_50 and ema_20 < ema_50 and 35 <= rsi <= 60:
        signal_type = "SHORT"
    else:
        signal_type = "WAIT"

    entry = stop = target = leverage = None
    if signal_type == "LONG":
        entry = price
        stop = entry - 1.5 * atr
        target = entry + 3.0 * atr
    elif signal_type == "SHORT":
        entry = price
        stop = entry + 1.5 * atr
        target = entry - 3.0 * atr

    if entry is not None:
        stop_distance_fraction = 1.5 * atr / entry
        leverage = max(1, min(10, floor(0.01 / stop_distance_fraction)))

    details = [
        f"Price is {'above' if price > ema_50 else 'below'} EMA 50.",
        f"EMA 20 is {'above' if ema_20 > ema_50 else 'below'} EMA 50.",
        f"RSI (14) is {rsi:.1f}.",
    ]
    if signal_type == "WAIT":
        details.append("The full trend and momentum conditions for a directional signal are not met.")

    funding_warning = None
    if abs(funding_rate) >= FUNDING_EXTREME_THRESHOLD:
        crowd = "longs" if funding_rate > 0 else "shorts"
        funding_warning = f"Funding is elevated; {crowd} may be crowded."
        details.append(funding_warning)
    details.append("Leverage is a volatility-based heuristic, not a recommendation.")

    return Analysis(
        timeframe=timeframe,
        symbol=SYMBOL,
        mark_price=price,
        change_24h=_optional_float(ticker.get("percentage")),
        funding_rate=funding_rate,
        signal_type=signal_type,
        entry_price=entry,
        stop_loss=stop,
        take_profit=target,
        rsi=rsi,
        ema_20=ema_20,
        ema_50=ema_50,
        atr=atr,
        max_leverage=leverage,
        funding_warning=funding_warning,
        notes=" ".join(details),
    )


def _optional_float(value):
    if value is None:
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None
