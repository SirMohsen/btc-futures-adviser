from decimal import Decimal

from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .models import TradeSignal
from .services.analyzer import TIMEFRAMES, MarketDataError, analyze_market


def _dashboard_context(request, timeframe):
    context = {
        "timeframe": timeframe,
        "timeframes": TIMEFRAMES,
        "signals": TradeSignal.objects.all()[:10],
        "analysis": None,
        "error": None,
    }
    try:
        context["analysis"] = analyze_market(timeframe)
    except MarketDataError as exc:
        context["error"] = str(exc)
    return context


def dashboard(request):
    timeframe = request.GET.get("timeframe", "1h")
    if timeframe not in TIMEFRAMES:
        timeframe = "1h"
    context = _dashboard_context(request, timeframe)
    template = (
        "adviser/partials/dashboard_panel.html"
        if request.headers.get("HX-Request") == "true"
        else "adviser/dashboard.html"
    )
    return render(request, template, context)


@require_POST
def save_signal(request):
    timeframe = request.POST.get("timeframe", "1h")
    if timeframe not in TIMEFRAMES:
        timeframe = "1h"

    try:
        analysis = analyze_market(timeframe)
    except MarketDataError as exc:
        context = _dashboard_context(request, timeframe)
        context["error"] = str(exc)
        return render(
            request,
            "adviser/partials/dashboard_panel.html",
            context,
            status=503,
        )

    TradeSignal.objects.create(
        timeframe=analysis.timeframe,
        signal_type=analysis.signal_type,
        entry_price=_decimal_or_none(analysis.entry_price),
        stop_loss=_decimal_or_none(analysis.stop_loss),
        take_profit=_decimal_or_none(analysis.take_profit),
        rsi=Decimal(str(analysis.rsi)),
        funding_rate=Decimal(str(analysis.funding_rate)),
        notes=analysis.notes,
    )
    if request.headers.get("HX-Request") != "true":
        messages.success(request, "The current signal was saved to the log.")
        return redirect(f"/?timeframe={timeframe}")

    context = _dashboard_context(request, timeframe)
    return render(request, "adviser/partials/dashboard_panel.html", context)


def _decimal_or_none(value):
    return Decimal(str(value)) if value is not None else None
