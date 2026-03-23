"""
forecast.py
-----------
A console application that prompts the user for a US city and state,
then queries the Open-Meteo API to display a 10-day weather forecast.

APIs used:
  - Open-Meteo Geocoding API : converts city/state name → latitude & longitude
  - Open-Meteo Forecast API  : retrieves daily weather data for those coordinates

Required third-party library:
  pip install requests
"""

import sys       # Used to call sys.exit() when we need to stop the program early
import requests  # Third-party library that makes HTTP requests (like a web browser would)


# ─────────────────────────────────────────────
# CONSTANTS  —  API base URLs defined once so
# they are easy to find and change if needed
# ─────────────────────────────────────────────

# Open-Meteo's free geocoding endpoint: turns a place name into coordinates
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"

# Open-Meteo's free weather forecast endpoint
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


# ─────────────────────────────────────────────
# STEP 1 — GET COORDINATES FOR THE CITY/STATE
# ─────────────────────────────────────────────

def get_coordinates(city, state):
    """
    Use the Open-Meteo Geocoding API to find the latitude and longitude
    for a given US city and state.

    The function searches for "<city>, <state>" and then filters the
    results to only those located in the United States. This prevents
    "Birmingham, Alabama" from matching "Birmingham, England".

    Parameters
    ----------
    city  : str  — e.g. "Lynchburg"
    state : str  — e.g. "Virginia"

    Returns
    -------
    tuple  (latitude, longitude, display_name)
        latitude     : float — north/south position
        longitude    : float — east/west position
        display_name : str   — the location label returned by the API

    Exits the program with an error message if:
      - the network request fails
      - no matching US location is found
    """

    # Search by city name only — the geocoding API does not reliably parse
    # "City, State" as a combined string. We apply the state filter ourselves
    # after receiving the results.
    params = {
        "name":     city,   # Just the city name for the API query
        "count":    10,     # Return up to 10 candidates so we can filter
        "language": "en",   # Prefer English place names
        "format":   "json"  # We want the response in JSON format
    }

    # ── Network request (wrapped in try/except for error handling) ──────────
    try:
        # requests.get() sends an HTTP GET request, just like a browser visiting a URL.
        # timeout=10 means: give up if the server doesn't respond within 10 seconds.
        response = requests.get(GEOCODING_URL, params=params, timeout=10)

        # raise_for_status() will throw an exception if the server returned
        # an HTTP error code (e.g. 404 Not Found, 500 Server Error).
        response.raise_for_status()

    except requests.exceptions.ConnectionError:
        # Raised when there is no internet connection or the server is unreachable
        print("Error: Could not connect to the geocoding service.")
        print("Please check your internet connection and try again.")
        sys.exit(1)   # Exit with code 1 (non-zero = something went wrong)

    except requests.exceptions.Timeout:
        # Raised when the server takes longer than our timeout= limit
        print("Error: The geocoding request timed out. Try again in a moment.")
        sys.exit(1)

    except requests.exceptions.HTTPError as e:
        # Raised by raise_for_status() for 4xx / 5xx HTTP responses
        print(f"Error: Received an unexpected response from the geocoding service: {e}")
        sys.exit(1)

    # ── Parse the JSON response ──────────────────────────────────────────────
    # response.json() converts the raw JSON text into a Python dictionary
    data = response.json()

    # The API returns a "results" key containing a list of matching locations.
    # If the key is missing or the list is empty, the place wasn't found.
    results = data.get("results", [])

    if not results:
        print(f"Location not found: '{city}, {state}'.")
        print("Please check your spelling and try again.")
        sys.exit(0)   # Exit cleanly — not an error, just no data

    # ── Filter to US + matching state ────────────────────────────────────────
    # Each result has "country_code" (e.g. "US") and "admin1" (the state name).
    # We check both so "Birmingham, Alabama" never matches "Birmingham, England"
    # or even "Birmingham, Michigan".
    state_lower = state.lower()
    us_results = [
        r for r in results
        if r.get("country_code") == "US"
        and state_lower in r.get("admin1", "").lower()
    ]

    if not us_results:
        print(f"No US location found for '{city}, {state}'.")
        print("Make sure you entered a valid US city and state.")
        sys.exit(0)

    # Use the first (best-ranked) US match
    best = us_results[0]

    # Extract the fields we need from the result dictionary
    latitude     = best["latitude"]
    longitude    = best["longitude"]
    # Build a readable display name; fall back gracefully if fields are missing
    display_name = best.get("name", city)
    admin1       = best.get("admin1", state)   # "admin1" is the state/province
    display_name = f"{display_name}, {admin1}"

    return latitude, longitude, display_name


# ─────────────────────────────────────────────
# STEP 2 — FETCH THE 10-DAY FORECAST
# ─────────────────────────────────────────────

def get_forecast(latitude, longitude):
    """
    Query the Open-Meteo Forecast API for a 10-day daily forecast at
    the given coordinates.

    Parameters
    ----------
    latitude  : float
    longitude : float

    Returns
    -------
    dict  — The "daily" section of the API response, containing parallel
            lists for dates, max temps, min temps, and precipitation sums.

    Exits with an error message on network or API failures.
    """

    # Parameters for the forecast request
    params = {
        "latitude":            latitude,
        "longitude":           longitude,
        "daily":               "temperature_2m_max,temperature_2m_min,precipitation_sum",
        # ↑ Ask for three daily variables:
        #   temperature_2m_max   — daily high temperature (2 m above ground)
        #   temperature_2m_min   — daily low temperature
        #   precipitation_sum    — total precipitation for the day
        "temperature_unit":    "fahrenheit",   # Requirement: Fahrenheit
        "precipitation_unit":  "inch",         # Requirement: inches
        "forecast_days":       10,             # We want exactly 10 days
        "timezone":            "America/New_York"  # Use Eastern time; close enough for US display
    }

    # ── Network request ──────────────────────────────────────────────────────
    try:
        response = requests.get(FORECAST_URL, params=params, timeout=10)
        response.raise_for_status()

    except requests.exceptions.ConnectionError:
        print("Error: Could not connect to the forecast service.")
        print("Please check your internet connection and try again.")
        sys.exit(1)

    except requests.exceptions.Timeout:
        print("Error: The forecast request timed out. Try again in a moment.")
        sys.exit(1)

    except requests.exceptions.HTTPError as e:
        print(f"Error: Received an unexpected response from the forecast service: {e}")
        sys.exit(1)

    # ── Parse JSON ───────────────────────────────────────────────────────────
    data = response.json()

    # The "daily" key holds all the day-by-day data we asked for
    if "daily" not in data:
        print("Error: The forecast service returned an unexpected data format.")
        sys.exit(1)

    return data["daily"]


# ─────────────────────────────────────────────
# STEP 3 — DISPLAY THE FORECAST TABLE
# ─────────────────────────────────────────────

def display_forecast(location_name, daily):
    """
    Print the 10-day forecast in a formatted table to the terminal.

    The "daily" dictionary contains parallel lists — each index i
    represents the same day across all lists.

    Parameters
    ----------
    location_name : str   — e.g. "Lynchburg, Virginia"
    daily         : dict  — the "daily" block from the Open-Meteo API
    """

    # Pull the individual data lists out of the dictionary
    dates     = daily["time"]                  # List of date strings, e.g. "2026-03-13"
    max_temps = daily["temperature_2m_max"]    # List of daily high temps (°F)
    min_temps = daily["temperature_2m_min"]    # List of daily low temps (°F)
    precip    = daily["precipitation_sum"]     # List of precipitation totals (inches)

    # ── Header ───────────────────────────────────────────────────────────────
    print(f"\n--- 10-Day Forecast for {location_name} ---\n")

    # Column headers — widths are chosen to align with the data rows below
    print(f"{'Date':<12} | {'Max Temp':>10} | {'Min Temp':>10} | {'Rain':>10}")
    print("-" * 52)   # A dividing line of dashes

    # ── Data rows ────────────────────────────────────────────────────────────
    # zip() lets us loop over all four lists at the same time,
    # receiving one value from each list per iteration.
    for date, high, low, rain in zip(dates, max_temps, min_temps, precip):

        # Some days may have None instead of a number if data is unavailable.
        # We replace None with 0.0 so the formatting doesn't crash.
        high = high if high is not None else 0.0
        low  = low  if low  is not None else 0.0
        rain = rain if rain is not None else 0.0

        # Format each value into a readable string:
        #   f"{high:.1f}°F"  → e.g. "57.2°F"  (one decimal place)
        high_str = f"{high:.1f}°F"
        low_str  = f"{low:.1f}°F"
        rain_str = f"{rain:.3f}inch"   # three decimals to match sample output

        # Print one row; the < and > inside the f-string control alignment:
        #   :<12  → left-align in a field 12 characters wide
        #   :>12  → right-align in a field 12 characters wide
        print(f"{date:<12} | {high_str:>10} | {low_str:>10} | {rain_str:>10}")


# ─────────────────────────────────────────────
# MAIN — ties everything together
# ─────────────────────────────────────────────

def main():
    """
    Entry point for the program.

    1. Prompt the user for city and state.
    2. Look up the coordinates for that location (US only).
    3. Fetch the 10-day forecast from Open-Meteo.
    4. Display the forecast table.
    """

    print("=== 10-Day Weather Forecast ===\n")

    # Collect and clean up the user's input (.strip() removes accidental spaces)
    city  = input("Enter city:  ").strip()
    state = input("Enter state: ").strip()

    # Basic check — don't proceed with empty input
    if not city or not state:
        print("Error: City and state cannot be blank.")
        sys.exit(1)

    # Step 1: Convert city/state → coordinates
    print(f"\nLooking up '{city}, {state}'...")
    latitude, longitude, location_name = get_coordinates(city, state)

    # Step 2: Fetch weather data
    print("Fetching forecast...\n")
    daily = get_forecast(latitude, longitude)

    # Step 3: Display results
    display_forecast(location_name, daily)


# ─────────────────────────────────────────────
# SCRIPT GUARD
# ─────────────────────────────────────────────

# Only run main() when this script is executed directly,
# not when it is imported by another Python file.
if __name__ == "__main__":
    main()