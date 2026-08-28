import os
import requests
from geopy.geocoders import Nominatim
from geopy.distance import geodesic
import logging
from app.core.config import settings

logger = logging.getLogger(__name__)

geolocator = Nominatim(user_agent="mandi-ai-bot")

def get_coordinates(location_name: str):
    """
    Geocodes a location name to (lat, lon) within Karnataka/India context.
    """
    try:
        location = geolocator.geocode(f"{location_name}, Karnataka, India")
        if location:
            return (location.latitude, location.longitude)
    except Exception as e:
        logger.error(f"Geocoding error: {e}")
    return None

def get_driving_distance_km(start_coords, end_coords):
    """
    Uses OpenRouteService API to calculate actual driving distance.
    Falls back to straight-line distance if API key is missing or API fails.
    """
    api_key = settings.ORS_API_KEY
    if not api_key or api_key == "your_openrouteservice_api_key_here":
        return geodesic(start_coords, end_coords).km
        
    try:
        headers = {
            'Accept': 'application/json, application/geo+json, application/gpx+xml, img/png; charset=utf-8',
            'Authorization': api_key,
            'Content-Type': 'application/json; charset=utf-8'
        }
        # ORS expects coordinates in [lon, lat] format
        body = {
            "coordinates": [
                [start_coords[1], start_coords[0]], 
                [end_coords[1], end_coords[0]]
            ]
        }
        response = requests.post(
            'https://api.openrouteservice.org/v2/directions/driving-car', 
            json=body, 
            headers=headers,
            timeout=10
        )
        response.raise_for_status()
        data = response.json()
        
        # Distance is returned in meters, convert to km
        distance_meters = data['routes'][0]['summary']['distance']
        return distance_meters / 1000.0
    except Exception as e:
        logger.error(f"ORS API Error: {e}, falling back to geodesic")
        return geodesic(start_coords, end_coords).km

def calculate_landed_cost(mandi_price_per_qtl, distance_km):
    """
    Calculates total landed cost per quintal (100kg).
    """
    # 1. Transportation Cost (₹3 per km per quintal)
    transport_cost = distance_km * 3.0
    
    # 2. Trader Margin (1% of base price)
    margin = mandi_price_per_qtl * 0.01
    
    # 3. Taxes / APMC Cess (approx 5%)
    taxes = mandi_price_per_qtl * 0.05
    
    # Total
    total_cost = mandi_price_per_qtl + transport_cost + margin + taxes
    
    return {
        "base_price": round(mandi_price_per_qtl, 2),
        "transport_cost": round(transport_cost, 2),
        "margin": round(margin, 2),
        "taxes": round(taxes, 2),
        "total_cost": round(total_cost, 2),
        "distance_km": round(distance_km, 1)
    }

def find_best_mandi(user_coords, mandi_prices):
    """
    Finds the cheapest mandi based on total landed cost.
    """
    best_mandi = None
    best_cost = float('inf')
    all_options = []
    
    for row in mandi_prices:
        mandi_coords = (row["lat"], row["lon"])
        distance = get_driving_distance_km(mandi_coords, user_coords)
        
        costs = calculate_landed_cost(row["price"], distance)
        costs["mandi_name"] = row["name"]
        
        all_options.append(costs)
        
        if costs["total_cost"] < best_cost:
            best_cost = costs["total_cost"]
            best_mandi = costs
            
    # Sort options by total cost to find next best
    all_options.sort(key=lambda x: x["total_cost"])
    
    return best_mandi, all_options
