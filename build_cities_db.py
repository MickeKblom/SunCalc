"""
Build cities database from GeoNames data.
Downloads cities with population > 5000 and extracts: name, country, state, lat, lon, timezone.

Run once: python build_cities_db.py
"""

import urllib.request
import zipfile
import os
import json

GEONAMES_URL = "https://download.geonames.org/export/dump/cities5000.zip"
COUNTRY_URL = "https://download.geonames.org/export/dump/countryInfo.txt"
ADMIN1_URL = "https://download.geonames.org/export/dump/admin1CodesASCII.txt"

# Countries where state/province is important for identification
COUNTRIES_WITH_STATES = {
    "US", "CA", "AU", "BR", "MX", "IN", "CN", "RU", "DE", "GB", "AR", "ID", "MY"
}

def download_file(url, filename):
    """Download a file if it doesn't exist."""
    if not os.path.exists(filename):
        print(f"Downloading {url}...")
        urllib.request.urlretrieve(url, filename)
        print(f"Saved to {filename}")
    else:
        print(f"Using cached {filename}")

def load_country_codes():
    """Load country code to name mapping."""
    download_file(COUNTRY_URL, "countryInfo.txt")
    countries = {}
    with open("countryInfo.txt", "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            parts = line.strip().split("\t")
            if len(parts) >= 5:
                code = parts[0]  # ISO code
                name = parts[4]  # Country name
                countries[code] = name
    return countries

def load_admin1_codes():
    """Load admin1 (state/province) codes to names mapping."""
    download_file(ADMIN1_URL, "admin1CodesASCII.txt")
    admin1 = {}
    with open("admin1CodesASCII.txt", "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) >= 2:
                # Format: "US.CA" -> "California"
                code = parts[0]  # e.g., "US.CA"
                name = parts[1]  # e.g., "California"
                admin1[code] = name
    return admin1

def build_cities_database():
    """Download GeoNames data and build cities.json."""
    
    # Download and extract cities data
    download_file(GEONAMES_URL, "cities5000.zip")
    
    if not os.path.exists("cities5000.txt"):
        print("Extracting cities5000.zip...")
        with zipfile.ZipFile("cities5000.zip", "r") as z:
            z.extract("cities5000.txt")
    
    # Load country codes and admin1 codes
    countries = load_country_codes()
    admin1_codes = load_admin1_codes()
    
    # GeoNames columns (tab-separated):
    # 0: geonameid, 1: name, 2: asciiname, 3: alternatenames, 4: latitude,
    # 5: longitude, 6: feature class, 7: feature code, 8: country code,
    # 9: cc2, 10: admin1 code, 11: admin2, 12: admin3, 13: admin4,
    # 14: population, 15: elevation, 16: dem, 17: timezone, 18: modification date
    
    print("Processing cities...")
    cities = []
    
    with open("cities5000.txt", "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) < 18:
                continue
            
            name = parts[1]
            lat = float(parts[4])
            lon = float(parts[5])
            country_code = parts[8]
            admin1_code = parts[10]  # State/province code
            population = int(parts[14]) if parts[14] else 0
            timezone = parts[17]
            
            country_name = countries.get(country_code, country_code)
            
            # Get state/province name for relevant countries
            state = ""
            if country_code in COUNTRIES_WITH_STATES and admin1_code:
                full_admin_code = f"{country_code}.{admin1_code}"
                state = admin1_codes.get(full_admin_code, "")
            
            city_entry = {
                "city": name,
                "country": country_name,
                "lat": round(lat, 4),
                "lon": round(lon, 4),
                "tz": timezone,
                "pop": population
            }
            
            # Only include state if it exists
            if state:
                city_entry["state"] = state
            
            cities.append(city_entry)
    
    # Sort by population (largest first)
    cities.sort(key=lambda x: x["pop"], reverse=True)
    
    # Remove population field (was just for sorting)
    for city in cities:
        del city["pop"]
    
    # Save to JSON (compact format to save space)
    output_file = "cities.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(cities, f, ensure_ascii=False, separators=(',', ':'))
    
    print(f"\nCreated {output_file} with {len(cities)} cities")
    print(f"File size: {os.path.getsize(output_file) / 1024:.1f} KB")
    
    # Show sample with states
    print("\nSample US cities:")
    us_cities = [c for c in cities if c["country"] == "United States"][:5]
    for c in us_cities:
        state = c.get("state", "")
        print(f"  {c['city']}, {state}, {c['country']}")
    
    # Cleanup temp files
    for temp_file in ["cities5000.zip", "cities5000.txt", "countryInfo.txt", "admin1CodesASCII.txt"]:
        if os.path.exists(temp_file):
            os.remove(temp_file)
            print(f"Removed {temp_file}")

if __name__ == "__main__":
    build_cities_database()
