import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import logging
from app.core.config import settings
from app.db.models import Mandi, Commodity, MandiPrice
import datetime

logger = logging.getLogger(__name__)

async def fetch_and_update_prices_from_api(session: AsyncSession, commodity_name: str) -> tuple[bool, str]:
    if not settings.AGMARKNET_API_KEY or not settings.AGMARKNET_RESOURCE_ID or settings.AGMARKNET_API_KEY == "your_agmarknet_api_key_here":
        return False, "AGMARKNET_API_KEY or AGMARKNET_RESOURCE_ID missing in .env."
        
    url = f"https://api.data.gov.in/resource/{settings.AGMARKNET_RESOURCE_ID}"
    params = {
        "api-key": settings.AGMARKNET_API_KEY,
        "format": "json",
        "filters[State]": "Karnataka",
        "filters[Commodity]": commodity_name
    }
    
    # We use a custom transport to enable retries if we were using a more complex setup,
    # but with httpx we can just implement a simple async retry loop
    max_retries = 3
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                data = response.json()
                break # Success
        except httpx.RequestError as e:
            if attempt == max_retries - 1:
                return False, f"API Error after {max_retries} attempts: {str(e)}"
            continue # Retry

    records = data.get("records", [])
    if not records:
        return False, f"No live prices found for {commodity_name} in Karnataka."
        
    # Get commodity ID
    stmt = select(Commodity).where(Commodity.name == commodity_name)
    result = await session.execute(stmt)
    commodity = result.scalar_one_or_none()
    
    if not commodity:
        return False, f"Commodity {commodity_name} not found in local DB."
    
    updated_count = 0
    for record in records:
        mandi_name = record.get("market") or record.get("Market")
        modal_price = record.get("modal_price") or record.get("Modal_Price")
        
        if not mandi_name or not modal_price:
            continue
            
        # Basic fuzzy match to known mandis
        stmt = select(Mandi).where(Mandi.name.like(f"%{mandi_name}%"))
        result = await session.execute(stmt)
        mandi = result.scalar_one_or_none()
        
        if mandi:
            # Check if price already exists
            stmt = select(MandiPrice).where(MandiPrice.mandi_id == mandi.id, MandiPrice.commodity_id == commodity.id)
            result = await session.execute(stmt)
            mandi_price = result.scalar_one_or_none()
            
            if mandi_price:
                mandi_price.price = float(modal_price)
                mandi_price.last_updated = datetime.datetime.now(datetime.timezone.utc)
            else:
                new_price = MandiPrice(mandi_id=mandi.id, commodity_id=commodity.id, price=float(modal_price))
                session.add(new_price)
                
            updated_count += 1
            
    await session.commit()
    return True, f"Successfully updated {updated_count} mandi prices for {commodity_name}."

async def get_mandi_prices_for_commodity(session: AsyncSession, commodity_id: int):
    stmt = select(MandiPrice, Mandi).join(Mandi).where(MandiPrice.commodity_id == commodity_id)
    result = await session.execute(stmt)
    
    prices = []
    for price, mandi in result.all():
        prices.append({
            "id": mandi.id,
            "name": mandi.name,
            "lat": mandi.lat,
            "lon": mandi.lon,
            "price": price.price
        })
    return prices
