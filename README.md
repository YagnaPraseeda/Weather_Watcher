# 🌦️ Weather Watcher

A Python data-engineering pipeline that ingests real-time weather data from the **OpenWeatherMap API**, transforms it, stores it in **SQLite**, runs data-quality checks, and provides analysis reports.

## Architecture

```
OpenWeatherMap API
       │
       ▼
 ┌───────────┐     ┌─────────────┐     ┌──────────┐
 │  Extract   │────▶│  Transform   │────▶│   Load   │
 │ (API call) │     │ (K→°C, UTC) │     │ (SQLite) │
 └───────────┘     └─────────────┘     └──────────┘
                                              │
                                    ┌─────────┴─────────┐
                                    ▼                   ▼
                            ┌────────────┐      ┌────────────┐
                            │  Quality   │      │  Analysis  │
                            │  Checks    │      │  Reports   │
                            └────────────┘      └────────────┘
```

## Project Structure

```
weather_watcher/
├── config/settings.py       # Configuration & environment variables
├── db/
│   ├── connection.py        # SQLite connection manager
│   └── models.py            # Schema definitions & init_db()
├── api/
│   └── weather_client.py    # OpenWeatherMap client with retry logic
├── etl/
│   ├── extract.py           # Fetch raw data from API
│   ├── transform.py         # Clean & normalise data
│   └── load.py              # Batch-insert into SQLite
├── quality/
│   └── checks.py            # Range, null, & freshness validations
├── analysis/
│   └── reports.py           # Tabular reports & summaries
├── main.py                  # CLI entry-point & scheduler
├── requirements.txt
├── .env.example
└── README.md
```

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Set Your API Key

```bash
cp .env.example .env
# Edit .env and replace 'your_api_key_here' with your real key
```

> Get a free API key at [openweathermap.org/api](https://openweathermap.org/api).

### 3. Initialise the Database

```bash
python main.py init-db
```

### 4. Fetch Weather Data

```bash
# Fetch all default cities
python main.py fetch

# Fetch specific cities
python main.py fetch --cities "London,Tokyo,Paris"
```

### 5. View Reports

```bash
# Latest weather for all cities
python main.py report --latest

# 7-day summary for a city
python main.py report --summary London --days 7

# Temperature trend
python main.py report --trend Tokyo --days 3

# Side-by-side comparison
python main.py report --compare

# Data quality summary
python main.py report --quality
```

### 6. Schedule Recurring Fetches

```bash
# Fetch every 30 minutes (default)
python main.py schedule

# Custom interval
python main.py schedule --interval 15
```

Press `Ctrl+C` to stop the scheduler.

## Default Cities

New York · London · Tokyo · Mumbai · Sydney

Edit `config/settings.py` to change the tracked cities.

## Data Quality Checks

| Check | Rule |
|---|---|
| **Null check** | Required fields must not be null |
| **Temperature range** | −90 °C to 60 °C |
| **Humidity range** | 0 % to 100 % |
| **Pressure range** | 870 hPa to 1085 hPa |
| **Freshness** | Data must be < 60 min old |

Results are logged to the `quality_log` table and viewable via `python main.py report --quality`.

## Tech Stack

- **Python 3.10+**
- **SQLite** — lightweight, serverless storage
- **requests** — HTTP client
- **python-dotenv** — environment variable loading
- **schedule** — simple periodic task runner
- **tabulate** — pretty console tables

## License

MIT
