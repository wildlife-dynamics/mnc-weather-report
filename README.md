# MNC Weather Report

![Daily temperature at three weather stations (made-up test data)](resources/thumbnail.png)

*Daily mean air temperature at three made-up weather stations, March to May 2026: the workflow's
mock test case. Every image in this repository is made from that synthetic data, not from Mara
North Conservancy's stations.*

Daily weather for Mara North Conservancy from its TAHMO weather stations in EarthRanger. For each
station and each day it works out the rainfall, temperatures, wind, humidity and air pressure,
draws one chart per variable with a line per station, and saves the daily figures as a CSV.

Documentation: **[wildlife-dynamics.github.io/mnc-weather-report](https://wildlife-dynamics.github.io/mnc-weather-report/)**
(User Guide and Troubleshooting).

## What it produces

**A station summary table** at the top of the dashboard, one row per station for the whole period:
total rain (mm), rain days (days with at least 1 mm), mean air temperature (°C), strongest gust
(m/s) and mean relative humidity (%).

**Seven charts** below it, one line per weather station, one value per day. Each chart's title says
which daily value it shows, e.g. *Air Temperature, daily mean*:

| Chart | Daily value | Unit |
|---|---|---|
| Precipitation | total rain for the day | mm |
| Temperature | mean surface air temperature | °C |
| Wind Speed | mean wind speed | m/s |
| Wind Gusts | strongest gust of the day | m/s |
| Soil Temperature | mean soil temperature | °C |
| Relative Humidity | mean relative humidity | % (the stations report a fraction, 0 to 1; the workflow converts) |
| Atmospheric Pressure | mean air pressure | mmHg (the stations report kPa; the workflow converts) |

A day is a calendar day in the time zone chosen on the form (Africa/Nairobi for Mara North), so an
evening storm counts on the day it fell. Each chart is also saved as an interactive HTML file and a
PNG image (2560 × 1440).

**A daily summary CSV**, `weather_summary_table.csv`: one row per station and day, with the seven
values above.

The seven chart images and the CSV are attached to the dashboard, so they can be downloaded from
the run's results.

![The dashboard's charts (made-up test data)](resources/preview-overview.png)

## Requirements

- An EarthRanger data source for Mara North Conservancy, with read access to observations.
- The weather stations in the subject group **ER2ER - From GMMF**. The group is fixed in the
  workflow; it is not on the form.

## Quick start

1. In Ecoscope, add this repository as a workflow template:
   `https://github.com/wildlife-dynamics/mnc-weather-report.git`
2. Open **MNC Weather Report** and fill in the form:

   | Card | Field | What to enter |
   |---|---|---|
   | Workflow Details | Workflow Name *(required)* | A name for this run, e.g. `Weather, November 2025` |
   | | Workflow Description | Optional notes |
   | Time Range | Since, Until *(required)* | The first and last day to report on |
   | | Timezone | Africa/Nairobi. Days are counted in this time zone; left empty, in UTC |
   | | Time Format *(advanced)* | How dates are written in the dashboard header. Leave the default |
   | Connect to EarthRanger | Data Source *(required)* | Your Mara North EarthRanger data source |

3. Click **Submit**. A two-month report takes a few minutes; most of it is fetching the
   observations and turning the charts into PNGs.

The [User Guide](https://wildlife-dynamics.github.io/mnc-weather-report/user-guide.html) has each
step in detail and explains how to read every chart.

## How the daily values are worked out

1. Fetch every observation of the **ER2ER - From GMMF** subject group in the time range.
2. Read the seven readings from each observation's details: `precipitation`,
   `surface_air_temperature`, `wind_speed`, `wind_gusts`, `soil_temperature`,
   `relative_humidity` and `atmospheric_pressure`. A reading the observation lacks is left blank.
3. Convert pressure from kPa to mmHg (× 7.50062) and relative humidity from a fraction to a
   percentage (× 100). The other readings are used as the stations send them: precipitation in mm
   per reading, temperatures in °C, wind in m/s.
4. Convert each reading's time to the time zone chosen on the form and take its calendar day. With
   no time zone chosen, days are counted in UTC.
5. Group by station and day: precipitation is **summed**, wind gusts take the day's **maximum**,
   every other variable is **averaged**.

## Output files

All files are written to the results folder (`ECOSCOPE_WORKFLOWS_RESULTS`).

| File | Contents |
|---|---|
| `weather_summary_table.csv` | The daily values, one row per station and day |
| `precipitation_readings_over_time.html` / `.png` | Precipitation chart |
| `temperature_readings_over_time.html` / `.png` | Temperature chart |
| `wind_speed_readings_over_time.html` / `.png` | Wind speed chart |
| `wind_gusts_readings_over_time.html` / `.png` | Wind gusts chart |
| `soil_temperature_readings_over_time.html` / `.png` | Soil temperature chart |
| `relative_humidity_readings_over_time.html` / `.png` | Relative humidity chart |
| `atmospheric_pressure_readings_over_time.html` / `.png` | Atmospheric pressure chart |

## Development

The workflow package (`ecoscope-workflows-mnc-weather-report-workflow/`) is generated from
[`spec.yaml`](spec.yaml). After editing the spec, recompile and commit the result:

```bash
pixi run --manifest-path pixi.toml --locked bash -c "./dev/recompile.sh --update"
```

It runs on `ecoscope-platform` 2.52.0 and `ecoscope-workflows-ext-custom` 0.4.0 (for the PNG
export). `pydeck` is listed in the spec only so that ext-custom's copy comes from conda-forge.

### Test cases

[`test-cases.yaml`](test-cases.yaml) has two:

- **`mock`**: offline, no EarthRanger. It replays three made-up stations from `dev/mock-io/`,
  written by [`dev/fixtures/build_mock_fixtures.py`](dev/fixtures/build_mock_fixtures.py) (seeded,
  hourly readings, March to May 2026). CI runs only this case.
- **`mnc-live`**: the real stations, through a data source named `mnc`. For checks on your own
  machine only.

```bash
./dev/pytest-cli.sh mnc_weather_report --case mock
# rebuild the made-up stations
pixi run --manifest-path ecoscope-workflows-mnc-weather-report-workflow/pixi.toml \
    python dev/fixtures/build_mock_fixtures.py
```

The thumbnail (`resources/thumbnail.png`) and the catalog preview images
(`resources/preview-*.png`, listed under `metadata.preview_images` in the spec) are outputs of the
`mock` case.

## License

[BSD 3-Clause](LICENSE)
