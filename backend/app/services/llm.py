import json
from openai import AsyncOpenAI
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "meta-llama/llama-3.1-8b-instruct"

def get_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=settings.OPENROUTER_API_KEY,
    )

async def extract_intent(user_input: str) -> dict:
    client = get_client()
    
    system_prompt = """
    You are an intelligent intent extractor for a Mandi Price WhatsApp bot in Karnataka.
    The user will ask for the price of a specific commodity in a specific location.
    
    You must extract TWO pieces of information:
    1. 'location': The city, town, or district in Karnataka the user is asking about (e.g. 'Bangalore', 'Tumkur', 'Mysore').
    2. 'commodity': The name of the agricultural commodity (e.g. 'Wheat', 'Tur (Arhar)', 'Soybean Meal', 'Mustard/Rapeseed DOC', 'Cottonseed Oilcake').
    
    Return the result strictly as a valid JSON object with these two keys. No markdown formatting, no explanations. Just the JSON string.
    Example: {"location": "Bangalore", "commodity": "Wheat"}
    """
    
    try:
        response = await client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_input}
            ],
            temperature=0.0
        )
        content = response.choices[0].message.content.strip()
        # Clean up any potential markdown block wrappers
        if content.startswith("```json"):
            content = content[7:-3]
        elif content.startswith("```"):
            content = content[3:-3]
            
        return json.loads(content)
    except Exception as e:
        logger.error(f"Error calling LLM: {e}")
        return {"error": str(e)}
