from fastapi import APIRouter, Request, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
import logging

from app.core.config import settings
from app.db.session import get_db
from app.services.llm import extract_intent
from app.services.agmarknet import fetch_and_update_prices_from_api, get_mandi_prices_for_commodity
from app.services.expense import get_coordinates, find_best_mandi
from app.services.whatsapp import send_whatsapp_message

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/webhook")
async def verify_webhook(request: Request):
    """
    Webhook verification for Meta WhatsApp API.
    """
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")
    
    if mode and token:
        if mode == "subscribe" and token == settings.WHATSAPP_VERIFY_TOKEN:
            logger.info("Webhook verified!")
            return int(challenge)
        else:
            raise HTTPException(status_code=403, detail="Verification failed")
    
    raise HTTPException(status_code=400, detail="Missing parameters")

@router.post("/webhook")
async def receive_message(request: Request, db: AsyncSession = Depends(get_db)):
    """
    Handles incoming messages from WhatsApp.
    """
    try:
        body = await request.json()
    except Exception:
        return {"status": "ok"} # Meta requires a 200 OK fast
        
    # Meta sends a lot of different status payloads; we only care about messages
    if body.get("object") == "whatsapp_business_account":
        for entry in body.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                messages = value.get("messages", [])
                
                for message in messages:
                    if message.get("type") == "text":
                        phone_number = message["from"]
                        text = message["text"]["body"]
                        
                        # Process message asynchronously (ideally in a background task, 
                        # but we await here for simplicity)
                        await process_incoming_message(phone_number, text, db)
                        
    return {"status": "ok"} # Always return 200 OK to Meta

async def process_incoming_message(phone_number: str, text: str, db: AsyncSession):
    # Send a quick acknowledgment so the user knows we're working on it
    await send_whatsapp_message(phone_number, "🤖 Understood! Processing your request...")
    
    # 1. Parse Intent with LLM
    intent = await extract_intent(text)
    
    if "error" in intent:
        await send_whatsapp_message(phone_number, "Sorry, I had trouble understanding that. Could you rephrase your location and the commodity you are looking for?")
        return
        
    location = intent.get("location")
    commodity = intent.get("commodity")
    
    if not location or not commodity:
        await send_whatsapp_message(phone_number, "Please provide both your location in Karnataka and the agricultural commodity you need.")
        return
        
    # 2. Geocode Location
    user_coords = get_coordinates(location)
    if not user_coords:
        await send_whatsapp_message(phone_number, f"I couldn't find coordinates for '{location}'. Please try a larger nearby town.")
        return
        
    # 3. Fetch latest prices
    success, msg = await fetch_and_update_prices_from_api(db, commodity)
    if not success:
        await send_whatsapp_message(phone_number, msg)
        return
        
    # 4. Read prices and calculate costs
    # We first need the commodity ID. We query it directly.
    from sqlalchemy import select
    from app.db.models import Commodity
    
    stmt = select(Commodity).where(Commodity.name == commodity)
    result = await db.execute(stmt)
    comm_obj = result.scalar_one_or_none()
    
    if not comm_obj:
        await send_whatsapp_message(phone_number, "Internal error: Commodity not found after update.")
        return
        
    prices = await get_mandi_prices_for_commodity(db, comm_obj.id)
    
    if not prices:
        await send_whatsapp_message(phone_number, f"No live price data available for {commodity} right now.")
        return
        
    # 5. Find the best Mandi
    best_mandi, all_options = find_best_mandi(user_coords, prices)
    
    if not best_mandi:
        await send_whatsapp_message(phone_number, "Couldn't calculate driving distances.")
        return
        
    # 6. Construct response
    response_text = f"✅ The cheapest option for {commodity} from {location} is *{best_mandi['mandi_name']}*.\n\n"
    response_text += f"📏 Distance: {best_mandi['distance_km']} km\n"
    response_text += f"💰 Estimated Landed Cost: *₹{best_mandi['total_cost']}* per quintal.\n\n"
    
    response_text += "Cost Breakdown:\n"
    response_text += f"- Base Price: ₹{best_mandi['base_price']}\n"
    response_text += f"- Transport: ₹{best_mandi['transport_cost']}\n"
    response_text += f"- Margin (1%): ₹{best_mandi['margin']}\n"
    response_text += f"- Taxes (5%): ₹{best_mandi['taxes']}\n\n"
    
    if len(all_options) > 1:
        next_best = all_options[1]
        response_text += f"Next best alternative: {next_best['mandi_name']} at ₹{next_best['total_cost']} ({next_best['distance_km']} km away)."
        
    await send_whatsapp_message(phone_number, response_text)
