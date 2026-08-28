import requests

api_key = "579b464db66ec23bdd00000101c11f7d82754bca7548438c3884cc5a"
# Resource ID for "Current Daily Price of Various Commodities from Various Markets (Mandi)"
# Common known ID: 9ef84268-d588-465a-a308-a864a43d0070
resource_id = "9ef84268-d588-465a-a308-a864a43d0070"

url = f"https://api.data.gov.in/resource/{resource_id}"
params = {
    "api-key": api_key,
    "format": "json",
    "limit": 1
}

try:
    response = requests.get(url, params=params)
    print(response.status_code)
    print(response.json())
except Exception as e:
    print(e)
