from unittest.mock import patch

from django.test import TestCase
import pandas as pd

from .models import TradeSignal
from .services.analyzer import Analysis, analyze_market


class DashboardTests(TestCase):
    @patch("adviser.views.analyze_market")
    def test_dashboard_renders_analysis(self, analyze):
        analyze.return_value = sample_analysis()
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "BTC/USDT Perpetual")
        self.assertContains(response, "LONG")

    @patch("adviser.views.analyze_market")
    def test_saving_signal_persists_snapshot(self, analyze):
        analyze.return_value = sample_analysis()
        response = self.client.post("/signals/save/", {"timeframe": "1h"})
        self.assertEqual(response.status_code, 302)
        signal = TradeSignal.objects.get()
        self.assertEqual(signal.signal_type, "LONG")
        self.assertEqual(signal.timeframe, "1h")

    @patch("adviser.views.analyze_market")
    def test_invalid_timeframe_falls_back_to_default(self, analyze):
        analyze.return_value = sample_analysis()
        response = self.client.get("/?timeframe=1m")
        self.assertEqual(response.status_code, 200)
        analyze.assert_called_once_with("1h")


def sample_analysis():
    return Analysis(
        timeframe="1h",
        symbol="BTC/USDT:USDT",
        mark_price=65000.0,
        change_24h=1.2,
        funding_rate=0.0001,
        signal_type="LONG",
        entry_price=65000.0,
        stop_loss=64500.0,
        take_profit=66000.0,
        rsi=52.0,
        ema_20=64900.0,
        ema_50=64800.0,
        atr=333.33,
        max_leverage=1,
        funding_warning=None,
        notes="Price is above EMA 50.",
    )


class AnalyzerTests(TestCase):
    @patch("adviser.services.analyzer.AverageTrueRange")
    @patch("adviser.services.analyzer.RSIIndicator")
    @patch("adviser.services.analyzer.EMAIndicator")
    @patch("adviser.services.analyzer._exchange")
    def test_long_signal_uses_atr_risk_levels(
        self, exchange_factory, ema_indicator, rsi_indicator, atr_indicator
    ):
        exchange = exchange_factory.return_value
        candles = [[index, 100, 102, 98, 100, 1] for index in range(100)]
        exchange.fetch_ohlcv.return_value = candles
        exchange.fetch_ticker.return_value = {
            "mark": 100,
            "last": 100,
            "percentage": 2.5,
        }
        exchange.fetch_funding_rate.return_value = {"fundingRate": 0.0002}

        ema_indicator.return_value.ema_indicator.side_effect = [
            pd.Series([99.0] * 100),
            pd.Series([98.0] * 100),
        ]
        rsi_indicator.return_value.rsi.return_value = pd.Series([50.0] * 100)
        atr_indicator.return_value.average_true_range.return_value = pd.Series([2.0] * 100)

        result = analyze_market("1h")

        self.assertEqual(result.signal_type, "LONG")
        self.assertEqual(result.entry_price, 100)
        self.assertEqual(result.stop_loss, 97)
        self.assertEqual(result.take_profit, 106)
        self.assertEqual(result.funding_rate_percent, 0.02)
