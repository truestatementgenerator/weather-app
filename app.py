"""
Flask application for the Weather Data Dashboard.

Routes:
    /              - Dashboard home, list cached locations
    /fetch         - Form to fetch new location + date range
    /location/<id> - View trends for a specific location
    /api/data      - JSON endpoint for raw data
    /export/<id>   - Export location data to CSV
"""

from flask import Flask, render_template, request, redirect, url_for, jsonify, send_file
from datetime import datetime, timedelta
import tempfile

import database as db
import weather_client as weather
import analysis

app = Flask(__name__)


@app.route('/')
def index():
    """Dashboard home - list all cached locations."""
    locations = db.get_all_locations()
    return render_template('index.html', locations=locations, us_cities=weather.US_CITIES)


@app.route('/fetch', methods=['GET', 'POST'])
def fetch():
    """Fetch historical data for a new location."""
    if request.method == 'POST':
        city_index = request.form.get('city_index', '')
        location_name = request.form.get('location', '').strip()
        search_lat = request.form.get('search_lat', '')
        search_lon = request.form.get('search_lon', '')
        search_name = request.form.get('search_name', '').strip()
        start_date = request.form.get('start_date', '')
        end_date = request.form.get('end_date', '')

        try:
            # Priority: 1) search suggestion with lat/lon, 2) dropdown, 3) free text geocode
            if search_lat and search_lon and search_name:
                # User selected from search suggestions
                lat, lon = float(search_lat), float(search_lon)
                formatted_name = search_name
            elif city_index and city_index != '':
                # Use pre-defined city coordinates
                formatted_name, lat, lon = weather.get_city_by_index(int(city_index))
            elif location_name:
                # Geocode custom location (fallback)
                lat, lon, formatted_name = weather.geocode_location(location_name)
            else:
                return render_template('index.html',
                                       locations=db.get_all_locations(),
                                       us_cities=weather.US_CITIES,
                                       error="Please select a city or search for a location")

            # Get or create location in database
            location_id = db.get_or_create_location(formatted_name, lat, lon)

            # Fetch weather data
            df = weather.fetch_historical_daily(lat, lon, start_date, end_date)

            # Save to database
            db.save_daily_weather(location_id, df)

            return redirect(url_for('location', location_id=location_id))

        except Exception as e:
            return render_template('index.html',
                                   locations=db.get_all_locations(),
                                   us_cities=weather.US_CITIES,
                                   error=f"Error: {str(e)}")

    # GET request - show form with default dates
    default_end = datetime.now().strftime('%Y-%m-%d')
    default_start = (datetime.now() - timedelta(days=365*2)).strftime('%Y-%m-%d')

    return render_template('index.html',
                           locations=db.get_all_locations(),
                           us_cities=weather.US_CITIES,
                           show_form=True,
                           default_start=default_start,
                           default_end=default_end)


@app.route('/location/<int:location_id>')
def location(location_id):
    """View trends for a specific location."""
    loc = db.get_location(location_id)
    if not loc:
        return redirect(url_for('index'))

    # Get date range from query params or use all data
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    # Fetch weather data
    df = db.get_daily_weather(location_id, start_date, end_date)

    if df.empty:
        return render_template('location.html', location=loc, charts={}, stats={}, error="No data available")

    # Generate charts and stats
    charts = analysis.generate_all_charts(df, loc['name'])
    stats = analysis.summary_stats(df)

    return render_template('location.html',
                           location=loc,
                           charts=charts,
                           stats=stats,
                           start_date=start_date or loc.get('data_start'),
                           end_date=end_date or loc.get('data_end'))


@app.route('/api/data/<int:location_id>')
def api_data(location_id):
    """JSON endpoint for raw weather data."""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    loc = db.get_location(location_id)
    if not loc:
        return jsonify({'error': 'Location not found'}), 404

    df = db.get_daily_weather(location_id, start_date, end_date)

    # Convert DataFrame to JSON-serializable format
    df_reset = df.reset_index()
    df_reset['date'] = df_reset['date'].dt.strftime('%Y-%m-%d')

    return jsonify({
        'location': loc,
        'data': df_reset.to_dict(orient='records')
    })


@app.route('/export/<int:location_id>')
def export(location_id):
    """Export location data to CSV."""
    loc = db.get_location(location_id)
    if not loc:
        return redirect(url_for('index'))

    df = db.get_daily_weather(location_id)
    if df.empty:
        return redirect(url_for('location', location_id=location_id))

    # Create temporary CSV file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
        df.to_csv(f)
        temp_path = f.name

    filename = f"{loc['name'].replace(', ', '_').replace(' ', '_')}_weather.csv"
    return send_file(temp_path, as_attachment=True, download_name=filename)


@app.route('/delete/<int:location_id>', methods=['POST'])
def delete(location_id):
    """Delete a location and its data."""
    db.delete_location(location_id)
    return redirect(url_for('index'))


@app.route('/api/search')
def api_search():
    """Search for locations using geocoding API. Returns suggestions."""
    query = request.args.get('q', '').strip()
    if not query or len(query) < 2:
        return jsonify({'results': [], 'error': 'Query too short'})

    try:
        results = weather.search_locations(query, count=8)
        return jsonify({'results': results})
    except Exception as e:
        return jsonify({'results': [], 'error': str(e)})


if __name__ == '__main__':
    app.run(debug=True, port=5000)
