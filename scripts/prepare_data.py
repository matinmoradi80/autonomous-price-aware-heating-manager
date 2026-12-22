"""Prepare the data of the replayed month (January 2026), one row per 15-minute slot.

The proposal replays one real winter month so that tests are repeatable. This script
builds the two files the system reads, with all times in Finnish time (Europe/Helsinki):

- data/prices.csv : day-ahead price of each slot (ENTSO-E, Finnish bidding zone)
- data/weather.csv: the outdoor temperature that really happened (played by the simulator)
                    and the forecast made 1 day earlier (used by the manager)

Both weather series come from the ECMWF model on Open-Meteo, so the forecast error
is a real forecast error and not a difference between two models.

Run once from the repo root:  python scripts/prepare_data.py
"""

import json
import urllib.request
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
RAW = DATA / "raw"
TZ = "Europe/Helsinki"

# The replayed month. One extra day at the end: on 31 January the manager already
# knows the prices of 1 February.
START = pd.Timestamp("2026-01-01", tz=TZ)
END = pd.Timestamp("2026-02-02", tz=TZ)

PRICES_CSV = RAW / "GUI_ENERGY_PRICES_202512312300-202612312300.csv"
HELSINKI = "latitude=60.17&longitude=24.94&timezone=Europe%2FHelsinki"
DAYS = "start_date=2025-12-31&end_date=2026-02-03"  # one day of margin on both sides
ACTUAL_URL = (
    "https://archive-api.open-meteo.com/v1/archive"
    f"?{HELSINKI}&{DAYS}&hourly=temperature_2m&models=ecmwf_ifs"
)
FORECAST_URL = (
    "https://previous-runs-api.open-meteo.com/v1/forecast"
    f"?{HELSINKI}&{DAYS}&models=ecmwf_ifs025"
    "&hourly=temperature_2m_previous_day1"
)


def load_prices():
    """Read the ENTSO-E export and convert it to Finnish time and c/kWh.

    ENTSO-E gives times in Central European time (CET/CEST). Around daylight-saving
    changes the time carries a "(CET)" or "(CEST)" label, used to tell apart the
    repeated hour in October.
    """
    df = pd.read_csv(PRICES_CSV)
    start_text = df["MTU (CET/CEST)"].str.split(" - ").str[0]
    is_summer_time = start_text.str.contains("(CEST)", regex=False).to_numpy()
    naive = pd.to_datetime(start_text.str.replace(r" \(.*\)", "", regex=True), format="%d/%m/%Y %H:%M:%S")
    slot_start = naive.dt.tz_localize("Europe/Brussels", ambiguous=is_summer_time).dt.tz_convert(TZ)

    prices = pd.DataFrame({"slot_start": slot_start, "price_eur_mwh": df["Day-ahead Price (EUR/MWh)"]})
    prices["price_c_kwh"] = prices["price_eur_mwh"] / 10  # 1 EUR/MWh = 0.1 c/kWh
    return prices[(prices["slot_start"] >= START) & (prices["slot_start"] < END)]


def download(url, cache_file):
    """Return the hourly table of an Open-Meteo request, downloading it only the first time."""
    if not cache_file.exists():
        with urllib.request.urlopen(url, timeout=60) as response:
            cache_file.write_bytes(response.read())
    hourly = pd.DataFrame(json.loads(cache_file.read_text(encoding="utf-8"))["hourly"])
    hourly["time"] = pd.to_datetime(hourly["time"]).dt.tz_localize(TZ)
    return hourly.set_index("time")


def load_weather():
    """Get the actual and forecast outdoor temperature, interpolated from hours to 15-minute slots."""
    actual = download(ACTUAL_URL, RAW / "openmeteo_actual.json")
    forecast = download(FORECAST_URL, RAW / "openmeteo_forecast.json")
    hourly = pd.DataFrame(
        {
            "temp_actual": actual["temperature_2m"],
            "temp_forecast": forecast["temperature_2m_previous_day1"],
        }
    )
    slots = pd.date_range(START, END, freq="15min", inclusive="left")
    weather = hourly.reindex(hourly.index.union(slots)).interpolate(method="time").reindex(slots)
    return weather.rename_axis("slot_start").reset_index()


if __name__ == "__main__":
    prices = load_prices()
    weather = load_weather()
    prices.to_csv(DATA / "prices.csv", index=False)
    weather.to_csv(DATA / "weather.csv", index=False, float_format="%.2f")

    print(f"prices : {len(prices)} slots from {prices['slot_start'].iloc[0]}, mean {prices['price_c_kwh'].mean():.2f} c/kWh")
    print(f"weather: {len(weather)} slots, mean {weather['temp_actual'].mean():.1f} °C, min {weather['temp_actual'].min():.1f} °C")
    error = (weather["temp_forecast"] - weather["temp_actual"]).abs().mean()
    print(f"forecast: mean absolute error {error:.2f} °C")
