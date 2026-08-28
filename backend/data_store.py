import sqlite3
import os
import requests
from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.path.join(os.path.dirname(__file__), "mandi_data.db")

MANDIS_DATA = [
    ("Bengaluru (Yeshwanthpur)", 13.0292, 77.5458),
    ("Mysuru (APMC Bandipalya)", 12.2709, 76.6669),
    ("Hubballi (APMC Amargol)", 15.3853, 75.1485),
    ("Raichur (APMC)", 16.2084, 77.3592),
    ("Tumkur (APMC)", 13.3421, 77.1009)
]

COMMODITIES_DATA = [
    ("Wheat",),
    ("Tur (Arhar)",),
    ("Mustard/Rapeseed DOC",),
    ("Soybean Meal",),
    ("Cottonseed Oilcake",)
]

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mandis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            lat REAL,
            lon REAL
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS commodities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mandi_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mandi_id INTEGER,
            commodity_id INTEGER,
            price REAL,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (mandi_id) REFERENCES mandis (id),
            FOREIGN KEY (commodity_id) REFERENCES commodities (id),
            UNIQUE(mandi_id, commodity_id)
        )
    """)
    
    # Insert seed data
    cursor.executemany("INSERT OR IGNORE INTO mandis (name, lat, lon) VALUES (?, ?, ?)", MANDIS_DATA)
    cursor.executemany("INSERT OR IGNORE INTO commodities (name) VALUES (?)", COMMODITIES_DATA)
    conn.commit()
    
    # Add some mock prices for testing so it doesn't fail if the API times out
    cursor.execute("SELECT name, id FROM mandis")
    mandi_map = dict(cursor.fetchall())
    
    cursor.execute("SELECT name, id FROM commodities")
    commodity_map = dict(cursor.fetchall())
    
    mock_prices = [
        ("Bengaluru (Yeshwanthpur)", "Wheat", 3100),
        ("Bengaluru (Yeshwanthpur)", "Tur (Arhar)", 10500),
        ("Mysuru (APMC Bandipalya)", "Wheat", 3050),
        ("Mysuru (APMC Bandipalya)", "Tur (Arhar)", 10400),
        ("Tumkur (APMC)", "Wheat", 3150),
        ("Tumkur (APMC)", "Tur (Arhar)", 10600)
    ]
    
    price_records = []
    for mandi_name, comm_name, price in mock_prices:
        if mandi_name in mandi_map and comm_name in commodity_map:
            price_records.append((mandi_map[mandi_name], commodity_map[comm_name], price))
            
    cursor.executemany(
        "INSERT OR IGNORE INTO mandi_prices (mandi_id, commodity_id, price) VALUES (?, ?, ?)", 
        price_records
    )
    
    conn.commit()
    conn.close()

def get_all_commodities():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM commodities ORDER BY id")
    res = cursor.fetchall()
    conn.close()
    return res

def get_commodity_by_name(name):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM commodities WHERE name = ? OR name LIKE ?", (name, f"%{name}%"))
    res = cursor.fetchone()
    conn.close()
    return res

def fetch_and_update_prices_from_api(commodity_name):
    """
    Fetches real price data from Agmarknet (data.gov.in) and updates the SQLite DB.
    Requires AGMARKNET_API_KEY and AGMARKNET_RESOURCE_ID in .env.
    """
    api_key = os.getenv("AGMARKNET_API_KEY")
    resource_id = os.getenv("AGMARKNET_RESOURCE_ID") # Data.gov.in resource ID changes periodically
    
    if not api_key or not resource_id or api_key == "your_agmarknet_api_key_here":
        return False, "AGMARKNET_API_KEY or AGMARKNET_RESOURCE_ID missing in .env. Cannot fetch live prices."
        
    url = f"https://api.data.gov.in/resource/{resource_id}"
    params = {
        "api-key": api_key,
        "format": "json",
        "filters[State]": "Karnataka",
        "filters[Commodity]": commodity_name
    }
    
    # Configure retry logic for flaky Agmarknet API
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    
    session = requests.Session()
    retry = Retry(connect=3, backoff_factor=1)
    adapter = HTTPAdapter(max_retries=retry)
    session.mount('http://', adapter)
    session.mount('https://', adapter)
    
    try:
        response = session.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
        
        records = data.get("records", [])
        if not records:
            return False, f"No live prices found for {commodity_name} in Karnataka."
            
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get commodity ID
        cursor.execute("SELECT id FROM commodities WHERE name = ?", (commodity_name,))
        row = cursor.fetchone()
        if not row:
            return False, f"Commodity {commodity_name} not found in local DB."
        commodity_id = row[0]
        
        updated_count = 0
        for record in records:
            mandi_name = record.get("market") or record.get("Market")
            modal_price = record.get("modal_price") or record.get("Modal_Price")
            
            if not mandi_name or not modal_price:
                continue
                
            # Basic fuzzy match or exact match to our known mandis
            cursor.execute("SELECT id FROM mandis WHERE name LIKE ?", (f"%{mandi_name}%",))
            m_row = cursor.fetchone()
            if m_row:
                mandi_id = m_row[0]
                cursor.execute("""
                    INSERT INTO mandi_prices (mandi_id, commodity_id, price, last_updated) 
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(mandi_id, commodity_id) DO UPDATE SET price = excluded.price, last_updated = CURRENT_TIMESTAMP
                """, (mandi_id, commodity_id, float(modal_price)))
                updated_count += 1
                
        conn.commit()
        conn.close()
        
        return True, f"Successfully updated {updated_count} mandi prices for {commodity_name}."
    
    except Exception as e:
        return False, f"API Error: {str(e)}"

def get_mandi_prices_for_commodity(commodity_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT m.id, m.name, m.lat, m.lon, mp.price
        FROM mandi_prices mp
        JOIN mandis m ON mp.mandi_id = m.id
        WHERE mp.commodity_id = ?
    """, (commodity_id,))
    res = cursor.fetchall()
    conn.close()
    
    return [
        {"id": row[0], "name": row[1], "lat": row[2], "lon": row[3], "price": row[4]}
        for row in res
    ]

if __name__ == "__main__":
    init_db()
    print("Database schema initialized successfully.")
