# Bot de alertas para Bitso (compra/venta)

Sí ✅. Este proyecto incluye un bot en Python que monitorea precios de Bitso y manda alertas por Telegram cuando detecta una posible señal de **compra** o **venta**.

## Qué hace
- Consulta trades recientes desde la API pública de Bitso.
- Calcula indicadores técnicos:
  - EMA rápida (default 9)
  - EMA lenta (default 21)
  - RSI (default 14)
- Genera señales:
  - **BUY** cuando EMA rápida > EMA lenta y RSI no está muy alto.
  - **SELL** cuando EMA rápida < EMA lenta y RSI no está muy bajo.
- Envía alertas por Telegram (si configuras token/chat_id).

> ⚠️ Solo es un sistema de alertas educativas. No es consejo financiero.

## Requisitos
- Python 3.10+
- `pip install -r requirements.txt`

## Configuración rápida
1. Copia variables de entorno:
   ```bash
   cp .env.example .env
   ```
2. Edita `.env` con tus valores.
3. Ejecuta:
   ```bash
   export $(grep -v '^#' .env | xargs)
   python bitso_alert_bot.py
   ```

## Variables de entorno
- `BOOK` (default `btc_mxn`)
- `POLL_SECONDS` (default `60`)
- `TRADES_LIMIT` (default `200`)
- `EMA_FAST_PERIOD` (default `9`)
- `EMA_SLOW_PERIOD` (default `21`)
- `RSI_PERIOD` (default `14`)
- `RSI_BUY_THRESHOLD` (default `55`)
- `RSI_SELL_THRESHOLD` (default `45`)
- `TELEGRAM_BOT_TOKEN` (opcional, recomendado)
- `TELEGRAM_CHAT_ID` (opcional, recomendado)

## Próximos pasos recomendados
- Agregar backtesting con datos históricos.
- Guardar señales en una base de datos.
- Integrar gestión de riesgo (stop loss / take profit).
- (Opcional) Ejecutar órdenes automáticas con API privada de Bitso.
