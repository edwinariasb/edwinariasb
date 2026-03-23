#!/usr/bin/env python3
"""Bot de alertas para oportunidades de compra/venta en Bitso.

Estrategia base:
- EMA rápida vs EMA lenta para detectar tendencia.
- RSI para evitar entradas en sobrecompra/sobreventa extrema.

No ejecuta órdenes reales por defecto; solo manda alertas por Telegram.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from statistics import mean
from typing import Iterable, List, Optional

import json
from urllib import parse, request

BITSO_BASE_URL = "https://api.bitso.com"
TELEGRAM_BASE_URL = "https://api.telegram.org"


@dataclass
class Config:
    book: str = os.getenv("BOOK", "btc_mxn")
    poll_seconds: int = int(os.getenv("POLL_SECONDS", "60"))
    trades_limit: int = int(os.getenv("TRADES_LIMIT", "200"))
    ema_fast_period: int = int(os.getenv("EMA_FAST_PERIOD", "9"))
    ema_slow_period: int = int(os.getenv("EMA_SLOW_PERIOD", "21"))
    rsi_period: int = int(os.getenv("RSI_PERIOD", "14"))
    rsi_buy_threshold: float = float(os.getenv("RSI_BUY_THRESHOLD", "55"))
    rsi_sell_threshold: float = float(os.getenv("RSI_SELL_THRESHOLD", "45"))
    telegram_bot_token: Optional[str] = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id: Optional[str] = os.getenv("TELEGRAM_CHAT_ID")


class BitsoAlertBot:
    def __init__(self, config: Config):
        self.config = config
        self._last_signal: Optional[str] = None

    def run_forever(self) -> None:
        self._notify("🤖 Bot de alertas Bitso iniciado.")
        print("Bot iniciado. Presiona Ctrl+C para detener.")

        while True:
            try:
                closes = self._get_recent_prices(
                    self.config.book, self.config.trades_limit
                )
                signal = self._compute_signal(closes)
                if signal and signal != self._last_signal:
                    msg = self._build_alert_message(signal, closes[-1])
                    self._notify(msg)
                    self._last_signal = signal
            except Exception as exc:  # pylint: disable=broad-except
                err_msg = f"⚠️ Error en ciclo del bot: {exc}"
                print(err_msg)
                self._notify(err_msg)

            time.sleep(self.config.poll_seconds)

    def _get_recent_prices(self, book: str, limit: int) -> List[float]:
        url = f"{BITSO_BASE_URL}/v3/trades/"
        query = parse.urlencode({"book": book, "limit": limit})
        with request.urlopen(f"{url}?{query}", timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))

        if not payload.get("success"):
            raise RuntimeError(f"Bitso respondió con error: {payload}")

        trades = payload.get("payload", [])
        if len(trades) < max(self.config.ema_slow_period, self.config.rsi_period) + 1:
            raise ValueError(
                "No hay suficientes trades para calcular indicadores. "
                f"Recibidos: {len(trades)}"
            )

        # Bitso suele devolver el trade más reciente primero, invertimos para serie temporal.
        closes = [float(t["price"]) for t in reversed(trades)]
        return closes

    def _compute_signal(self, closes: List[float]) -> Optional[str]:
        ema_fast = self._ema(closes, self.config.ema_fast_period)
        ema_slow = self._ema(closes, self.config.ema_slow_period)
        rsi = self._rsi(closes, self.config.rsi_period)

        latest_fast = ema_fast[-1]
        latest_slow = ema_slow[-1]
        latest_rsi = rsi[-1]

        print(
            f"Precio={closes[-1]:.2f} | EMA{self.config.ema_fast_period}={latest_fast:.2f} "
            f"| EMA{self.config.ema_slow_period}={latest_slow:.2f} | RSI={latest_rsi:.2f}"
        )

        bullish_trend = latest_fast > latest_slow
        bearish_trend = latest_fast < latest_slow

        if bullish_trend and latest_rsi >= self.config.rsi_buy_threshold:
            return "BUY"
        if bearish_trend and latest_rsi <= self.config.rsi_sell_threshold:
            return "SELL"
        return None

    def _build_alert_message(self, signal: str, price: float) -> str:
        action = "COMPRA" if signal == "BUY" else "VENTA"
        return (
            f"📢 Señal detectada: {action}\n"
            f"Par: {self.config.book}\n"
            f"Precio estimado: {price:.2f} MXN\n"
            "⚠️ Esto es una alerta automática y no consejo financiero."
        )

    def _notify(self, message: str) -> None:
        print(message)
        if not self.config.telegram_bot_token or not self.config.telegram_chat_id:
            return

        url = f"{TELEGRAM_BASE_URL}/bot{self.config.telegram_bot_token}/sendMessage"
        data = json.dumps({"chat_id": self.config.telegram_chat_id, "text": message}).encode("utf-8")
        req = request.Request(url, data=data, headers={"Content-Type": "application/json"})
        with request.urlopen(req, timeout=15):
            pass

    @staticmethod
    def _ema(values: Iterable[float], period: int) -> List[float]:
        values = list(values)
        if len(values) < period:
            raise ValueError("No hay suficientes datos para EMA")

        multiplier = 2 / (period + 1)
        ema_values = [mean(values[:period])]

        for price in values[period:]:
            ema_values.append((price - ema_values[-1]) * multiplier + ema_values[-1])

        # Alinear tamaño con la serie original replicando el primer valor.
        padding = [ema_values[0]] * (period - 1)
        return padding + ema_values

    @staticmethod
    def _rsi(values: Iterable[float], period: int) -> List[float]:
        values = list(values)
        if len(values) <= period:
            raise ValueError("No hay suficientes datos para RSI")

        gains: List[float] = []
        losses: List[float] = []

        for i in range(1, len(values)):
            delta = values[i] - values[i - 1]
            gains.append(max(delta, 0))
            losses.append(abs(min(delta, 0)))

        avg_gain = mean(gains[:period])
        avg_loss = mean(losses[:period])
        rsi_values = [50.0] * period

        for i in range(period, len(gains)):
            avg_gain = ((avg_gain * (period - 1)) + gains[i]) / period
            avg_loss = ((avg_loss * (period - 1)) + losses[i]) / period

            if avg_loss == 0:
                rsi_values.append(100.0)
                continue

            rs = avg_gain / avg_loss
            rsi_values.append(100 - (100 / (1 + rs)))

        # Alinear con el largo de prices
        return [50.0] + rsi_values


def main() -> None:
    config = Config()
    bot = BitsoAlertBot(config)
    bot.run_forever()


if __name__ == "__main__":
    main()
