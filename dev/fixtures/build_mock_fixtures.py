"""Build the synthetic weather station observations that mock-IO test runs use.

With ``mock_io: true``, ``dev/pytest-cli.sh`` serves the parquet file written here in place of
``get_subjectgroup_observations``, so a run never calls EarthRanger. Everything in it is made
up (seeded, so a rebuild writes the same data): three weather stations, "Station A", "Station B"
and "Station C", each reporting once an hour from 1 March to 31 May 2026 in Nairobi time, the long
rains.

Each observation carries the fields the workflow reads from ``extra__observation_details``, named
and scaled as the TAHMO stations send them (checked against Mara North's stations in December 2026;
the real stations report every 5 minutes, these once an hour):

- ``precipitation``: rain in the hour (mm). Afternoon and evening storms, a few in early March,
  most in April, easing through May: roughly 350 to 500 mm over the three months.
- ``surface_air_temperature`` (°C): a daily cycle between about 12 and 28.
- ``soil_temperature`` (°C): the air temperature, damped and a few hours later.
- ``relative_humidity``: a fraction (0 to 1, occasionally a little over 1 when saturated), as
  TAHMO sends it; high at night and after rain, low in the afternoon. The workflow shows it as %.
- ``wind_speed`` and ``wind_gusts`` (m/s): light, about 1 m/s, stronger in the afternoon, with
  windier and calmer spells; gusts about twice the speed, strongest in storms.
- ``atmospheric_pressure`` (kPa): about 83.5, the pressure at the Mara's altitude, with the
  twice-daily tide. The workflow converts it to mmHg.

Station B sits a little higher (cooler, lower pressure) and Station C a little lower (warmer), so
the three lines on each chart can be told apart.

The thumbnail and the preview images in ``resources/`` are outputs of the ``mock`` test case.
The test cases in ``test-cases.yaml`` cover these dates; change both together.

From the repo root, after compiling:

    pixi run --manifest-path ecoscope-workflows-mnc-weather-report-workflow/pixi.toml \\
        python dev/fixtures/build_mock_fixtures.py
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

MOCK_IO = Path(__file__).resolve().parent.parent / "mock-io"
OBSERVATIONS = MOCK_IO / "get-subjectgroup-observations.example-return.parquet"

SEED = 20261222
NAMESPACE = uuid.UUID("7d3f2b8e-4c61-4a0e-9f35-2e8b6c1d0a47")
# Whole days in Nairobi time (UTC+3): 1 March 00:00 to 31 May 24:00 local.
START, END = "2026-02-28 21:00", "2026-05-31 21:00"
EAT = 3  # hours ahead of UTC; the daily cycles follow local time

# name: (longitude, latitude, temperature offset °C, pressure offset kPa, rain factor)
STATIONS = {
    "Station A": (35.040, -1.300, 0.0, 0.00, 1.0),
    "Station B": (35.110, -1.220, -1.8, -0.45, 0.95),
    "Station C": (34.960, -1.360, 0.6, 0.15, 1.1),
}


def _readings(name: str, rng: np.random.Generator) -> pd.DataFrame:
    lon, lat, dt, dp, rain_factor = STATIONS[name]
    fixtime = pd.date_range(START, END, freq="1h", tz="UTC", inclusive="left")
    hour = ((fixtime.hour + EAT) % 24).to_numpy()
    day = ((fixtime - fixtime[0]).total_seconds() / 86_400).to_numpy()
    n = len(fixtime)

    # Day-to-day weather: an anomaly that persists for a few days (shared by every reading that
    # day), on top of a season that is warmest in early March and coolest at the end of May.
    days = n // 24 + 1
    anomaly = np.empty(days)
    anomaly[0] = rng.normal(0, 1.0)
    for k in range(1, days):
        anomaly[k] = 0.7 * anomaly[k - 1] + rng.normal(0, 0.75)
    drift = anomaly.repeat(24)[:n]
    season = np.exp(-(((day - 45) / 28) ** 2))  # the rains, peaking in mid April
    warmth = 1.5 - 3.0 * day / day[-1]

    # Air temperature: warmest about 14:00, coolest about 05:00.
    cycle = 6.0 * np.sin((hour - 8) / 24 * 2 * np.pi)
    air = 20.5 + dt + warmth + cycle + drift + rng.normal(0, 0.4, n)

    # Rain: storms start in the afternoon or evening; cool, cloudy spells are wetter.
    afternoon = np.where((hour >= 14) & (hour <= 21), 1.0, 0.15)
    p_rain = np.clip(
        0.095 * (0.25 + season) * afternoon * rain_factor * np.exp(-0.45 * drift),
        0,
        0.6,
    )
    raining = rng.random(n) < p_rain
    precipitation = np.where(raining, rng.gamma(1.3, 4.0, n), 0.0)
    # Rain cools the air for a few hours.
    wet = pd.Series(precipitation).rolling(4, min_periods=1).sum().to_numpy()
    air = air - np.minimum(wet, 12) * 0.2

    # Soil follows the air, damped and about four hours later.
    soil = (
        21.5
        + dt
        + 0.8 * warmth
        + 0.35 * np.roll(cycle, 4)
        + drift * 0.6
        + rng.normal(0, 0.15, n)
    )

    # A fraction (0 to 1), as TAHMO sends it; saturated air can read a little over 1.
    humidity = (
        np.clip(
            92
            - 2.4 * (air - 14)
            + 6 * season
            + np.minimum(wet, 10) * 2.5
            + rng.normal(0, 3, n),
            25,
            102,
        )
        / 100
    )

    # Wind: stronger in the afternoon, with windier and calmer spells lasting a few days.
    breezy = np.empty(days)
    breezy[0] = 0.0
    for k in range(1, days):
        breezy[k] = 0.6 * breezy[k - 1] + rng.normal(0, 0.5)
    breeze = breezy.repeat(24)[:n]
    wind = np.clip(
        0.9
        + 0.6 * breeze
        + 0.8 * np.sin((hour - 9) / 24 * 2 * np.pi)
        + rng.gamma(2, 0.2, n),
        0.1,
        None,
    )
    # Gusts: a little above the hour's mean wind, stronger in storms.
    gusts = wind * (1.7 + rng.gamma(2, 0.15, n)) + np.where(
        raining, rng.gamma(2, 1.6, n), 0
    )

    tide = 0.12 * np.cos((hour - 10) / 12 * 2 * np.pi)
    pressure = 83.5 + dp + tide + drift * 0.12 - season * 0.1 + rng.normal(0, 0.03, n)

    details = [
        json.dumps(
            {
                "precipitation": round(float(r), 1),
                "surface_air_temperature": round(float(t), 1),
                "soil_temperature": round(float(s), 1),
                "relative_humidity": round(float(h), 3),
                "wind_speed": round(float(w), 2),
                "wind_gusts": round(float(g), 2),
                "atmospheric_pressure": round(float(p), 3),
            }
        )
        for r, t, s, h, w, g, p in zip(
            precipitation, air, soil, humidity, wind, gusts, pressure
        )
    ]

    subject_id = str(uuid.uuid5(NAMESPACE, name))
    ids = [str(uuid.uuid5(NAMESPACE, f"{name}-{t.isoformat()}")) for t in fixtime]
    return gpd.GeoDataFrame(
        {
            "id": ids,
            "extra__id": ids,
            "extra__created_at": fixtime.shift(5, freq="min"),
            "extra__recorded_at": fixtime,
            "extra__source": str(uuid.uuid5(NAMESPACE, f"{name}-source")),
            "extra__exclusion_flags": 0,
            "extra__observation_details": details,
            "extra__subject_id": subject_id,
            "extra__subject__id": subject_id,
            "extra__subject__name": name,
            "extra__subject__subject_type": "stationary-object",
            "extra__subject__subject_subtype": "weather_station",
            "extra__subject__sex": None,
            "extra__subject__hex": "#1f77b4",
            "groupby_col": subject_id,
            "fixtime": fixtime,
            "junk_status": False,
        },
        geometry=gpd.points_from_xy([lon] * n, [lat] * n),
        crs=4326,
    ).set_index("id")


def main() -> None:
    rng = np.random.default_rng(SEED)
    observations = pd.concat([_readings(name, rng) for name in STATIONS])
    MOCK_IO.mkdir(parents=True, exist_ok=True)
    observations.to_parquet(OBSERVATIONS)

    counts = observations.groupby("extra__subject__name").size().to_dict()
    print(
        f"Wrote {len(observations)} readings for {counts} to {OBSERVATIONS} "
        f"({OBSERVATIONS.stat().st_size / 1e3:.0f} kB)"
    )


if __name__ == "__main__":
    main()
