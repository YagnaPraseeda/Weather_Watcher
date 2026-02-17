"""
Weather Watcher -- Streamlit Dashboard
Run with:  streamlit run dashboard.py
"""

import sys
import sqlite3
from pathlib import Path

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# Ensure project root is on the path so we can import our modules
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config.settings import DB_PATH, DEFAULT_CITIES, WEATHER_PROVIDER
from db.models import init_db
from etl.extract import extract
from etl.transform import transform
from etl.load import load
from quality.checks import run_quality_checks

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Weather Watcher",
    page_icon="=",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS for a premium dark look
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    /* ---------- global ---------- */
    .stApp {
        background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
    }
    section[data-testid="stSidebar"] {
        background: rgba(15, 12, 41, 0.95);
        border-right: 1px solid rgba(255,255,255,0.08);
    }

    /* ---------- metric cards ---------- */
    div[data-testid="stMetric"] {
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        padding: 16px 20px;
        backdrop-filter: blur(10px);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(100, 100, 255, 0.15);
    }
    div[data-testid="stMetric"] label {
        color: #a5b4fc !important;
        font-weight: 500;
    }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: #e0e7ff !important;
        font-size: 1.8rem !important;
        font-weight: 700;
    }

    /* ---------- headers ---------- */
    h1, h2, h3 {
        color: #e0e7ff !important;
    }
    .gradient-header {
        background: linear-gradient(90deg, #667eea, #764ba2);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 2.6rem;
        font-weight: 800;
        margin-bottom: 0;
    }
    .sub-header {
        color: #94a3b8;
        font-size: 1.05rem;
        margin-top: -8px;
        margin-bottom: 24px;
    }

    /* ---------- dataframe ---------- */
    .stDataFrame {
        border-radius: 12px;
        overflow: hidden;
    }

    /* ---------- tabs ---------- */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        background: rgba(255,255,255,0.05);
        border-radius: 8px 8px 0 0;
        border: 1px solid rgba(255,255,255,0.1);
        color: #a5b4fc;
        padding: 8px 20px;
    }
    .stTabs [aria-selected="true"] {
        background: rgba(102, 126, 234, 0.2);
        border-color: #667eea;
        color: #e0e7ff;
    }

    /* ---------- buttons ---------- */
    .stButton > button {
        background: linear-gradient(135deg, #667eea, #764ba2);
        color: white;
        border: none;
        border-radius: 8px;
        padding: 0.5rem 1.5rem;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    .stButton > button:hover {
        transform: translateY(-1px);
        box-shadow: 0 4px 15px rgba(102, 126, 234, 0.4);
    }

    /* ---------- sidebar inputs ---------- */
    .stTextInput input, .stSelectbox select {
        background: rgba(255,255,255,0.08) !important;
        border: 1px solid rgba(255,255,255,0.15) !important;
        color: #e0e7ff !important;
        border-radius: 8px !important;
    }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def get_db_connection():
    """Get a read-only connection to the database."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


@st.cache_data(ttl=30)
def load_latest_weather():
    """Load the most recent weather reading for each city."""
    query = """
        SELECT city, country, temperature_c, feels_like_c,
               humidity, pressure, wind_speed, wind_direction,
               weather_main, weather_desc, clouds_pct,
               visibility, fetched_at
        FROM weather_data
        WHERE id IN (SELECT MAX(id) FROM weather_data GROUP BY city)
        ORDER BY city
    """
    conn = get_db_connection()
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df


@st.cache_data(ttl=30)
def load_temperature_history(days=7):
    """Load historical temperature readings."""
    query = f"""
        SELECT city, temperature_c, feels_like_c, humidity,
               wind_speed, weather_main, fetched_at
        FROM weather_data
        WHERE fetched_at >= datetime('now', '-{days} days')
        ORDER BY fetched_at
    """
    conn = get_db_connection()
    df = pd.read_sql_query(query, conn)
    conn.close()
    if not df.empty:
        df["fetched_at"] = pd.to_datetime(df["fetched_at"])
    return df


@st.cache_data(ttl=30)
def load_quality_summary():
    """Load quality check summary."""
    query = """
        SELECT status, COUNT(*) as count
        FROM quality_log
        GROUP BY status
        ORDER BY status
    """
    conn = get_db_connection()
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df


@st.cache_data(ttl=30)
def load_all_cities():
    """Get list of all cities in the database."""
    query = "SELECT DISTINCT city FROM weather_data ORDER BY city"
    conn = get_db_connection()
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df["city"].tolist() if not df.empty else []


def get_weather_emoji(weather_main):
    """Map weather condition to an emoji."""
    mapping = {
        "Clear": "☀️", "Clouds": "☁️", "Rain": "🌧️",
        "Drizzle": "🌦️", "Thunderstorm": "⛈️", "Snow": "🌨️",
        "Fog": "🌫️", "Mist": "🌫️", "Haze": "🌫️",
    }
    return mapping.get(weather_main, "🌡️")


def get_wind_direction_label(deg):
    """Convert degrees to compass direction."""
    if deg is None:
        return "N/A"
    dirs = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
            "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    idx = round(deg / 22.5) % 16
    return dirs[idx]


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## Controls")

    # Fetch button
    st.markdown("### Fetch Data")
    custom_cities_input = st.text_input(
        "Cities (comma-separated)",
        placeholder="e.g. Paris, Berlin, Seoul",
    )

    col_a, col_b = st.columns(2)
    with col_a:
        fetch_default = st.button("Fetch Default", use_container_width=True)
    with col_b:
        fetch_custom = st.button("Fetch Custom", use_container_width=True)

    if fetch_default:
        with st.spinner("Fetching weather data..."):
            raw = extract(DEFAULT_CITIES)
            if raw:
                clean = transform(raw)
                load(clean)
                run_quality_checks(clean)
                st.cache_data.clear()
                st.success(f"Fetched {len(raw)} cities!")
            else:
                st.error("No data fetched.")

    if fetch_custom and custom_cities_input.strip():
        cities = [c.strip() for c in custom_cities_input.split(",") if c.strip()]
        with st.spinner(f"Fetching {len(cities)} cities..."):
            raw = extract(cities)
            if raw:
                clean = transform(raw)
                load(clean)
                run_quality_checks(clean)
                st.cache_data.clear()
                st.success(f"Fetched {len(raw)} cities!")
            else:
                st.error("No data fetched.")

    st.divider()

    # Settings
    st.markdown("### Settings")
    chart_days = st.slider("History (days)", 1, 30, 7)
    provider_label = "Open-Meteo (free)" if WEATHER_PROVIDER == "open_meteo" else "OpenWeatherMap"
    st.info(f"Provider: **{provider_label}**")

    st.divider()
    st.caption("Weather Watcher v1.0")
    st.caption("Data Engineering Project")


# ---------------------------------------------------------------------------
# Main content
# ---------------------------------------------------------------------------

# Header
st.markdown('<p class="gradient-header">Weather Watcher</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Real-time weather monitoring dashboard</p>', unsafe_allow_html=True)

# Ensure DB exists
init_db()

# Load data
df_latest = load_latest_weather()

if df_latest.empty:
    st.warning("No weather data yet. Use the sidebar to fetch data first!")
    st.stop()


# ---------------------------------------------------------------------------
# Weather Cards Row
# ---------------------------------------------------------------------------
st.markdown("### Current Weather")

cols = st.columns(min(len(df_latest), 5))
for i, (_, row) in enumerate(df_latest.iterrows()):
    with cols[i % len(cols)]:
        emoji = get_weather_emoji(row["weather_main"])
        wind_dir = get_wind_direction_label(row.get("wind_direction"))
        st.metric(
            label=f"{emoji} {row['city']}, {row['country'] or ''}",
            value=f"{row['temperature_c']:.1f} C",
            delta=f"Feels {row['feels_like_c']:.1f} C",
        )
        st.caption(
            f"{row['weather_desc']}  |  "
            f"Humidity: {row['humidity']}%  |  "
            f"Wind: {row['wind_speed']:.1f} m/s {wind_dir}"
        )

st.divider()


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tab_overview, tab_charts, tab_data, tab_quality = st.tabs(
    ["Overview", "Charts", "Raw Data", "Quality"]
)


# ---- Tab: Overview ----
with tab_overview:
    col1, col2 = st.columns([2, 1])

    with col1:
        st.markdown("#### City Comparison")
        fig_bar = px.bar(
            df_latest.sort_values("temperature_c", ascending=True),
            x="temperature_c",
            y="city",
            orientation="h",
            color="temperature_c",
            color_continuous_scale=["#667eea", "#764ba2", "#f093fb"],
            labels={"temperature_c": "Temperature (C)", "city": ""},
            text="temperature_c",
        )
        fig_bar.update_traces(texttemplate="%{text:.1f} C", textposition="outside")
        fig_bar.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color="#e0e7ff",
            coloraxis_showscale=False,
            height=max(250, len(df_latest) * 50),
            margin=dict(l=0, r=60, t=10, b=10),
            xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
            yaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    with col2:
        st.markdown("#### Weather Distribution")
        weather_counts = df_latest["weather_main"].value_counts().reset_index()
        weather_counts.columns = ["weather", "count"]
        fig_pie = px.pie(
            weather_counts,
            values="count",
            names="weather",
            color_discrete_sequence=["#667eea", "#764ba2", "#f093fb", "#4fd1c5", "#f6ad55"],
            hole=0.4,
        )
        fig_pie.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color="#e0e7ff",
            height=300,
            margin=dict(l=10, r=10, t=10, b=10),
            showlegend=True,
            legend=dict(font=dict(color="#a5b4fc")),
        )
        st.plotly_chart(fig_pie, use_container_width=True)

    # Humidity & Wind Gauges
    st.markdown("#### Humidity & Wind Speed")
    hum_cols = st.columns(min(len(df_latest), 5))
    for i, (_, row) in enumerate(df_latest.iterrows()):
        with hum_cols[i % len(hum_cols)]:
            fig_gauge = go.Figure(go.Indicator(
                mode="gauge+number",
                value=row["humidity"] or 0,
                title={"text": row["city"], "font": {"size": 14, "color": "#a5b4fc"}},
                number={"suffix": "%", "font": {"color": "#e0e7ff"}},
                gauge={
                    "axis": {"range": [0, 100], "tickcolor": "#a5b4fc"},
                    "bar": {"color": "#667eea"},
                    "bgcolor": "rgba(255,255,255,0.05)",
                    "bordercolor": "rgba(255,255,255,0.1)",
                    "steps": [
                        {"range": [0, 30], "color": "rgba(246,173,85,0.2)"},
                        {"range": [30, 70], "color": "rgba(79,209,197,0.2)"},
                        {"range": [70, 100], "color": "rgba(102,126,234,0.2)"},
                    ],
                },
            ))
            fig_gauge.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color="#e0e7ff",
                height=200,
                margin=dict(l=20, r=20, t=40, b=10),
            )
            st.plotly_chart(fig_gauge, use_container_width=True)


# ---- Tab: Charts ----
with tab_charts:
    df_hist = load_temperature_history(chart_days)

    if df_hist.empty:
        st.info("Not enough historical data yet. Fetch data multiple times to see trends.")
    else:
        all_cities = df_hist["city"].unique().tolist()
        selected_cities = st.multiselect(
            "Select cities to chart",
            options=all_cities,
            default=all_cities[:5],
        )

        if selected_cities:
            df_filtered = df_hist[df_hist["city"].isin(selected_cities)]

            # Temperature trend
            st.markdown("#### Temperature Trend")
            fig_temp = px.line(
                df_filtered,
                x="fetched_at",
                y="temperature_c",
                color="city",
                markers=True,
                labels={"temperature_c": "Temp (C)", "fetched_at": "Time", "city": "City"},
                color_discrete_sequence=["#667eea", "#764ba2", "#f093fb", "#4fd1c5", "#f6ad55"],
            )
            fig_temp.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color="#e0e7ff",
                height=400,
                xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
                yaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
                legend=dict(font=dict(color="#a5b4fc")),
                margin=dict(l=10, r=10, t=10, b=10),
            )
            st.plotly_chart(fig_temp, use_container_width=True)

            # Humidity trend
            st.markdown("#### Humidity Trend")
            fig_hum = px.line(
                df_filtered,
                x="fetched_at",
                y="humidity",
                color="city",
                markers=True,
                labels={"humidity": "Humidity (%)", "fetched_at": "Time", "city": "City"},
                color_discrete_sequence=["#4fd1c5", "#f6ad55", "#667eea", "#764ba2", "#f093fb"],
            )
            fig_hum.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color="#e0e7ff",
                height=350,
                xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
                yaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
                legend=dict(font=dict(color="#a5b4fc")),
                margin=dict(l=10, r=10, t=10, b=10),
            )
            st.plotly_chart(fig_hum, use_container_width=True)

            # Wind speed comparison
            st.markdown("#### Wind Speed by City")
            df_latest_filtered = df_latest[df_latest["city"].isin(selected_cities)]
            fig_wind = px.bar(
                df_latest_filtered.sort_values("wind_speed", ascending=True),
                x="wind_speed",
                y="city",
                orientation="h",
                color="wind_speed",
                color_continuous_scale=["#4fd1c5", "#667eea", "#764ba2"],
                labels={"wind_speed": "Wind (m/s)", "city": ""},
                text="wind_speed",
            )
            fig_wind.update_traces(texttemplate="%{text:.1f}", textposition="outside")
            fig_wind.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color="#e0e7ff",
                coloraxis_showscale=False,
                height=max(200, len(df_latest_filtered) * 50),
                margin=dict(l=0, r=60, t=10, b=10),
                xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
                yaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
            )
            st.plotly_chart(fig_wind, use_container_width=True)


# ---- Tab: Raw Data ----
with tab_data:
    st.markdown("#### Latest Weather Data")
    st.dataframe(
        df_latest.style.format({
            "temperature_c": "{:.1f}",
            "feels_like_c": "{:.1f}",
            "wind_speed": "{:.1f}",
        }),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("#### Historical Data")
    df_hist_all = load_temperature_history(chart_days)
    if not df_hist_all.empty:
        st.dataframe(
            df_hist_all.sort_values("fetched_at", ascending=False),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No historical data available yet.")

    # Stats summary
    st.markdown("#### Statistical Summary")
    if not df_hist_all.empty:
        stats = df_hist_all.groupby("city").agg(
            readings=("temperature_c", "count"),
            avg_temp=("temperature_c", "mean"),
            min_temp=("temperature_c", "min"),
            max_temp=("temperature_c", "max"),
            avg_humidity=("humidity", "mean"),
            avg_wind=("wind_speed", "mean"),
        ).round(1).reset_index()
        st.dataframe(stats, use_container_width=True, hide_index=True)


# ---- Tab: Quality ----
with tab_quality:
    st.markdown("#### Data Quality Summary")
    df_quality = load_quality_summary()
    if df_quality.empty:
        st.info("No quality checks have been run yet.")
    else:
        q_cols = st.columns(3)
        for i, (_, row) in enumerate(df_quality.iterrows()):
            with q_cols[i % 3]:
                status = row["status"]
                count = row["count"]
                if status == "PASS":
                    color = "#4fd1c5"
                    icon = "[PASS]"
                elif status == "FAIL":
                    color = "#fc8181"
                    icon = "[FAIL]"
                else:
                    color = "#f6ad55"
                    icon = "[WARN]"
                st.markdown(
                    f'<div style="background:rgba(255,255,255,0.05);border:1px solid {color}30;'
                    f'border-radius:12px;padding:20px;text-align:center;">'
                    f'<p style="color:{color};font-size:2rem;margin:0;font-weight:700">{count}</p>'
                    f'<p style="color:#a5b4fc;margin:0">{icon} {status}</p></div>',
                    unsafe_allow_html=True,
                )

    st.divider()

    # Recent quality issues
    st.markdown("#### Recent Quality Issues")
    query = """
        SELECT city, check_name, status, details, checked_at
        FROM quality_log
        WHERE status != 'PASS'
        ORDER BY checked_at DESC
        LIMIT 50
    """
    conn = get_db_connection()
    df_issues = pd.read_sql_query(query, conn)
    conn.close()
    if df_issues.empty:
        st.success("No quality issues found. All checks passed!")
    else:
        st.dataframe(df_issues, use_container_width=True, hide_index=True)
