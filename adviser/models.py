from django.db import models


class TradeSignal(models.Model):
    class SignalType(models.TextChoices):
        LONG = "LONG", "Long"
        SHORT = "SHORT", "Short"
        WAIT = "WAIT", "Wait"

    timestamp = models.DateTimeField(auto_now_add=True)
    timeframe = models.CharField(max_length=5)
    signal_type = models.CharField(max_length=5, choices=SignalType.choices)
    entry_price = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    stop_loss = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    take_profit = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    rsi = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    funding_rate = models.DecimalField(max_digits=12, decimal_places=8, null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.get_signal_type_display()} ({self.timeframe}) @ {self.timestamp:%Y-%m-%d %H:%M}"
