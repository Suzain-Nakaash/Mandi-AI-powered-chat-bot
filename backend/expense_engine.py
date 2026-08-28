import os
import requests
import data_store
from dotenv import load_dotenv

load_dotenv()

# Constants for expense calculation
FREIGHT_RATE_PER_KM = 3.0  # ₹3 per quintal per km (mock estimate)
MARGIN_PERCENT = 0.01      # 1%
TAX_PERCENT = 0.05         # 5%

# Mock user location map (City -> (Lat, Lon)) to simulate geocoding
USER_LOCATIONS = {
    "bengaluru": (12.9716, 77.5946),
    "bangalore": (12.9716, 77.5946),
    "mysuru": (12.2958, 76.6394),
    "mysore": (12.2958, 76.6394),
    "hubballi": (15.3647, 75.1240),
    "hubli": (15.3647, 75.1240),
    "mangaluru": (12.9141, 74.8560),
    "mangalore": (12.9141, 74.8560),
    "tumkur": (13.3392, 77.1016),
    "tumakuru": (13.3392, 77.1016),
    "belagavi": (15.8497, 74.4977),
    "belgaum": (15.8497, 74.4977),
    "raichur": (16.2011, 77.3601),
    "bidar": (17.9104, 77.5199),
    "ballari": (15.1394, 76.9214),
    "bellary": (15.1394, 76.9214),
    "shimoga": (13.9299, 75.5681),
    "shivamogga": (13.9299, 75.5681),
    "davangere": (14.4644, 75.9218)
}

def get_user_coordinates(location_name):
    """Mocks a Geocoding API by returning coordinates for known cities in Karnataka."""
    return USER_LOCATIONS.get(location_name.strip().lower())

def get_driving_distance_km(start_coords, end_coords):
    """
    Uses OpenRouteService API to calculate actual driving distance.
    Falls back to straight-line distance if API key is missing.
    start_coords/end_coords: (lat, lon)
    """
    api_key = os.getenv("ORS_API_KEY")
    if not api_key or api_key == "your_ors_api_key_here":
        # Fallback to straight-line distance
        from geopy.distance import geodesic
        return geodesic(start_coords, end_coords).kilometers
        
    url = "https://api.openrouteservice.org/v2/directions/driving-car"
    
    # ORS expects coordinates in [lon, lat] format
    headers = {
        'Accept': 'application/json, application/geo+json, application/gpx+xml, img/png; charset=utf-8',
        'Authorization': api_key
    }
    
    start_lon_lat = f"{start_coords[1]},{start_coords[0]}"
    end_lon_lat = f"{end_coords[1]},{end_coords[0]}"
    
    params = {
        'start': start_lon_lat,
        'end': end_lon_lat
    }
    
    response = requests.get(url, headers=headers, params=params)
    response.raise_for_status()
    
    data = response.json()
    try:
        distance_meters = data['features'][0]['properties']['segments'][0]['distance']
        return distance_meters / 1000.0
    except (KeyError, IndexError):
        raise ValueError("Could not parse distance from OpenRouteService response.")

def calculate_landed_cost(mandi_price, distance_km):
    """
    Delivery Rate = X Rate + Transportation + 1% Margin + 5% (if any)
    """
    transportation_cost = distance_km * FREIGHT_RATE_PER_KM
    base_cost = mandi_price + transportation_cost
    margin = base_cost * MARGIN_PERCENT
    tax = (base_cost + margin) * TAX_PERCENT
    
    total_cost = base_cost + margin + tax
    
    return {
        "mandi_price": mandi_price,
        "distance_km": round(distance_km, 1),
        "transportation_cost": round(transportation_cost, 2),
        "margin": round(margin, 2),
        "tax": round(tax, 2),
        "total_cost": round(total_cost, 2)
    }

def get_cheapest_mandi(user_location, commodity_name):
    user_coords = get_user_coordinates(user_location)
    if not user_coords:
        return None, f"Location '{user_location}' not recognized. Try cities like Bengaluru, Mysuru, Hubballi, Tumkur."
        
    commodity = data_store.get_commodity_by_name(commodity_name)
    if not commodity:
        return None, f"Commodity '{commodity_name}' not found."
        
    mandi_prices = data_store.get_mandi_prices_for_commodity(commodity[0])
    if not mandi_prices:
        return None, f"No live prices available for {commodity[1]} in the database. Ensure the API fetch succeeded."
        
    results = []
    
    for mandi in mandi_prices:
        mandi_coords = (mandi["lat"], mandi["lon"])
        
        try:
            distance_km = get_driving_distance_km(user_coords, mandi_coords)
        except ValueError as e:
            return None, f"Distance API Error: {str(e)}"
        except Exception as e:
            return None, f"Network Error contacting ORS: {str(e)}"
            
        cost_breakdown = calculate_landed_cost(mandi["price"], distance_km)
        
        result = {
            "mandi_name": mandi["name"],
            "commodity": commodity[1],
            "cost_breakdown": cost_breakdown
        }
        results.append(result)
        
    # Sort by total cost (cheapest first)
    results.sort(key=lambda x: x["cost_breakdown"]["total_cost"])
    
    return results, None
