import httpx
import logging
from app.core.config import settings

logger = logging.getLogger(__name__)

async def send_whatsapp_message(to_phone_number: str, text: str):
    """
    Sends a text message using Meta WhatsApp Cloud API.
    """
    if not settings.WHATSAPP_TOKEN or not settings.WHATSAPP_PHONE_NUMBER_ID or settings.WHATSAPP_TOKEN == "your_whatsapp_access_token_here":
        logger.warning("WhatsApp credentials not set. Mocking message send:")
        logger.warning(f"To: {to_phone_number}\nMessage: {text}")
        return
        
    url = f"https://graph.facebook.com/v17.0/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone_number,
        "type": "text",
        "text": {
            "body": text
        }
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, json=payload, headers=headers, timeout=10.0)
            response.raise_for_status()
            logger.info(f"Message sent to {to_phone_number} successfully.")
        except httpx.HTTPStatusError as e:
            logger.error(f"WhatsApp API error: {e.response.text}")
        except Exception as e:
            logger.error(f"Failed to send WhatsApp message: {e}")
