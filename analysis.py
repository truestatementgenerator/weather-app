"""
Weather data analysis and visualization module.

Uses pandas for data manipulation and seaborn/matplotlib for charts.
"""

import io
import base64
from pathlib import Path
from typing import Optional

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend for server use
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import seaborn as sns

# Set seaborn style
sns.set_theme(style="whitegrid", palette="muted")

CHARTS_DIR = Path(__file__).parent / "static" / "charts"
CHARTS_DIR.mkdir(parents=True, exist_ok=True)


def _fig_to_base64(fig) -> str:
    """Convert matplotlib figure to base64 string for embedding in HTML."""
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=100, bbox_inches='tight', facecolor='white')
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode('utf-8')
    plt.close(fig)
    return f"data:image/png;base64,{img_base64}"


def _save_fig(fig, filename: str) -> str:
    """Save figure to charts directory and return the relative path."""
    filepath = CHARTS_DIR / filename
    fig.savefig(filepath, dpi=100, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    return f"/static/charts/{filename}"


def temperature_trend(df: pd.DataFrame, title: str = "Temperature Trend") -> str:
    """
    Create a temperature trend chart showing max, min, and mean temperatures.

    Args:
        df: DataFrame with temp_max, temp_min, temp_mean columns
        title: Chart title

    Returns:
        Base64-encoded PNG image string
    """
    fig, ax = plt.subplots(figsize=(12, 5))

    # Plot temperature bands
    if 'temp_max' in df.columns and 'temp_min' in df.columns:
        ax.fill_between(
            df.index, df['temp_min'], df['temp_max'],
            alpha=0.3, color='coral', label='Min-Max Range'
        )

    if 'temp_mean' in df.columns:
        ax.plot(df.index, df['temp_mean'], color='firebrick', linewidth=1.5, label='Mean Temp')

    ax.set_xlabel('Date')
    ax.set_ylabel('Temperature (°F)')
    ax.set_title(title)
    ax.legend(loc='upper right')

    # Format x-axis dates
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    fig.autofmt_xdate()

    return _fig_to_base64(fig)


def monthly_temperature_boxplot(df: pd.DataFrame, title: str = "Monthly Temperature Distribution") -> str:
    """
    Create boxplot showing temperature distribution by month.

    Args:
        df: DataFrame with temp_mean column
        title: Chart title

    Returns:
        Base64-encoded PNG image string
    """
    if 'temp_mean' not in df.columns or df.empty:
        return ""

    # Add month column
    plot_df = df.copy()
    plot_df['month'] = plot_df.index.month
    plot_df['month_name'] = plot_df.index.strftime('%b')

    # Sort by month number for correct ordering
    month_order = plot_df.groupby('month')['month_name'].first().sort_index().values

    fig, ax = plt.subplots(figsize=(12, 5))
    sns.boxplot(data=plot_df, x='month_name', y='temp_mean', order=month_order, ax=ax, palette='coolwarm')

    ax.set_xlabel('Month')
    ax.set_ylabel('Mean Temperature (°F)')
    ax.set_title(title)

    return _fig_to_base64(fig)


def yearly_temperature_comparison(df: pd.DataFrame, title: str = "Year-over-Year Temperature") -> str:
    """
    Create line chart comparing temperatures across years.

    Args:
        df: DataFrame with temp_mean column spanning multiple years
        title: Chart title

    Returns:
        Base64-encoded PNG image string
    """
    if 'temp_mean' not in df.columns or df.empty:
        return ""

    plot_df = df.copy()
    plot_df['year'] = plot_df.index.year
    plot_df['day_of_year'] = plot_df.index.dayofyear

    years = plot_df['year'].unique()
    if len(years) < 2:
        return ""

    fig, ax = plt.subplots(figsize=(12, 5))

    colors = sns.color_palette("viridis", len(years))
    for i, year in enumerate(sorted(years)):
        year_data = plot_df[plot_df['year'] == year]
        # Use rolling average to smooth the data
        smoothed = year_data['temp_mean'].rolling(window=7, center=True).mean()
        ax.plot(year_data['day_of_year'], smoothed, label=str(year), color=colors[i], alpha=0.8)

    ax.set_xlabel('Day of Year')
    ax.set_ylabel('Mean Temperature (°F, 7-day avg)')
    ax.set_title(title)
    ax.legend(title='Year', bbox_to_anchor=(1.02, 1), loc='upper left')

    plt.tight_layout()
    return _fig_to_base64(fig)


def precipitation_chart(df: pd.DataFrame, title: str = "Precipitation") -> str:
    """
    Create a precipitation bar chart.

    Args:
        df: DataFrame with precipitation column
        title: Chart title

    Returns:
        Base64-encoded PNG image string
    """
    if 'precipitation' not in df.columns or df.empty:
        return ""

    fig, ax = plt.subplots(figsize=(12, 4))

    # For large datasets, aggregate by month
    if len(df) > 365:
        monthly = df['precipitation'].resample('M').sum()
        ax.bar(monthly.index, monthly.values, width=20, color='steelblue', alpha=0.7)
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
        ax.set_ylabel('Monthly Precipitation (mm)')
    else:
        ax.bar(df.index, df['precipitation'], width=1, color='steelblue', alpha=0.7)
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
        ax.set_ylabel('Daily Precipitation (mm)')

    ax.set_xlabel('Date')
    ax.set_title(title)
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    fig.autofmt_xdate()

    return _fig_to_base64(fig)


def monthly_precipitation_heatmap(df: pd.DataFrame, title: str = "Monthly Precipitation Heatmap") -> str:
    """
    Create a heatmap showing precipitation by month and year.

    Args:
        df: DataFrame with precipitation column spanning multiple years
        title: Chart title

    Returns:
        Base64-encoded PNG image string
    """
    if 'precipitation' not in df.columns or df.empty:
        return ""

    plot_df = df.copy()
    plot_df['year'] = plot_df.index.year
    plot_df['month'] = plot_df.index.month

    # Aggregate by year and month
    monthly = plot_df.groupby(['year', 'month'])['precipitation'].sum().unstack()

    if monthly.empty or len(monthly) < 2:
        return ""

    # Rename columns to month names
    monthly.columns = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                       'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][:len(monthly.columns)]

    fig, ax = plt.subplots(figsize=(12, max(4, len(monthly) * 0.5)))
    sns.heatmap(monthly, annot=True, fmt='.0f', cmap='Blues', ax=ax, cbar_kws={'label': 'mm'})

    ax.set_xlabel('Month')
    ax.set_ylabel('Year')
    ax.set_title(title)

    return _fig_to_base64(fig)


def summary_stats(df: pd.DataFrame) -> dict:
    """
    Calculate summary statistics for the weather data.

    Args:
        df: DataFrame with weather columns

    Returns:
        Dictionary of summary statistics
    """
    stats = {
        'date_range': {
            'start': df.index.min().strftime('%Y-%m-%d') if not df.empty else None,
            'end': df.index.max().strftime('%Y-%m-%d') if not df.empty else None,
            'days': len(df),
        },
        'temperature': {},
        'precipitation': {},
    }

    if 'temp_mean' in df.columns:
        stats['temperature'] = {
            'mean': round(df['temp_mean'].mean(), 1),
            'std': round(df['temp_mean'].std(), 1),
            'min': round(df['temp_min'].min(), 1) if 'temp_min' in df.columns else None,
            'max': round(df['temp_max'].max(), 1) if 'temp_max' in df.columns else None,
            'hottest_day': df['temp_max'].idxmax().strftime('%Y-%m-%d') if 'temp_max' in df.columns else None,
            'coldest_day': df['temp_min'].idxmin().strftime('%Y-%m-%d') if 'temp_min' in df.columns else None,
        }

    if 'precipitation' in df.columns:
        stats['precipitation'] = {
            'total': round(df['precipitation'].sum(), 1),
            'mean_daily': round(df['precipitation'].mean(), 2),
            'max_daily': round(df['precipitation'].max(), 1),
            'rainy_days': int((df['precipitation'] > 0.1).sum()),
            'wettest_day': df['precipitation'].idxmax().strftime('%Y-%m-%d'),
        }

    return stats


def generate_all_charts(df: pd.DataFrame, location_name: str) -> dict:
    """
    Generate all available charts for a location's weather data.

    Args:
        df: DataFrame with weather data
        location_name: Name for chart titles

    Returns:
        Dictionary with chart names as keys and base64 images as values
    """
    charts = {}

    if not df.empty:
        charts['temperature_trend'] = temperature_trend(df, f"Temperature Trend - {location_name}")
        charts['monthly_boxplot'] = monthly_temperature_boxplot(df, f"Monthly Temperature - {location_name}")
        charts['yearly_comparison'] = yearly_temperature_comparison(df, f"Year-over-Year - {location_name}")
        charts['precipitation'] = precipitation_chart(df, f"Precipitation - {location_name}")
        charts['precipitation_heatmap'] = monthly_precipitation_heatmap(df, f"Precipitation Heatmap - {location_name}")

    # Filter out empty charts
    return {k: v for k, v in charts.items() if v}
