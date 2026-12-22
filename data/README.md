# Data

Replay data for January 2026, Helsinki / Finnish bidding zone. Every time is in
`Europe/Helsinki` and every row is one 15-minute slot.

| File | Content |
|---|---|
| `prices.csv` | `slot_start`, `price_eur_mwh`, `price_c_kwh`: day-ahead spot price for each slot |
| `weather.csv` | `slot_start`, `temp_actual`, `temp_forecast` (°C) |

`raw/` holds the original files the two CSVs are built from: the ENTSO-E price export
and the two Open-Meteo responses. To rebuild the CSVs, run `python scripts/prepare_data.py`
from the repo root (it works offline, because the raw files are already here).

## Sources

- **Prices:** ENTSO-E Transparency Platform, day-ahead prices for BZN|FI, CSV export
  (times in CET/CEST, converted to Finnish time). The first hour of 1 January (00:00–01:00 EET)
  is not in the export, so the replay starts at 01:00.
- **Actual outdoor temperature:** Open-Meteo Historical Weather API, ECMWF IFS analysis.
  The simulator plays this as the real weather.
- **Forecast:** Open-Meteo Previous Runs API, ECMWF IFS 0.25°: the forecast issued one day
  before each hour. The manager plans with it. In January 2026 its mean absolute error is
  about 0.94 °C.
  Hourly values are interpolated linearly to 15-minute slots.

Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0), price data by
[ENTSO-E](https://transparency.entsoe.eu/).
