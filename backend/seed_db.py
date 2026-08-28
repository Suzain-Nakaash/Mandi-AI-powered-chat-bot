import asyncio
from app.db.session import AsyncSessionLocal
from app.db.models import Mandi, Commodity

MANDIS_DATA = [
    {"name": "Bengaluru (Yeshwanthpur)", "lat": 13.0292, "lon": 77.5458},
    {"name": "Mysuru (APMC Bandipalya)", "lat": 12.2709, "lon": 76.6669},
    {"name": "Hubballi (APMC Amargol)", "lat": 15.3853, "lon": 75.1485},
    {"name": "Raichur (APMC)", "lat": 16.2084, "lon": 77.3592},
    {"name": "Tumkur (APMC)", "lat": 13.3421, "lon": 77.1009}
]

COMMODITIES_DATA = [
    {"name": "Wheat"},
    {"name": "Tur (Arhar)"},
    {"name": "Mustard/Rapeseed DOC"},
    {"name": "Soybean Meal"},
    {"name": "Cottonseed Oilcake"}
]

async def seed():
    async with AsyncSessionLocal() as session:
        for item in MANDIS_DATA:
            session.add(Mandi(**item))
        for item in COMMODITIES_DATA:
            session.add(Commodity(**item))
        await session.commit()
        print("Database seeded!")

if __name__ == "__main__":
    asyncio.run(seed())
