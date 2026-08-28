import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# We use meta-llama/llama-3.1-8b-instruct as a fast default on OpenRouter
DEFAULT_MODEL = "meta-llama/llama-3.1-8b-instruct"

def get_client():
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY is not set in .env")
        
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
    )

def extract_intent(user_message, available_commodities):
    """
    Uses the LLM to parse location and commodity from natural language.
    """
    client = get_client()
    
    system_prompt = f"""You are an intent extraction assistant for a Mandi chatbot in Karnataka.
The user wants to find the cheapest mandi (market) for a commodity.

Available commodities in our database: {available_commodities}

Extract the 'location' (city/district) and the 'commodity' the user is asking about.
If they mention a commodity similar to one in our database, map it to the exact name in our database.
Respond ONLY with a valid JSON object with 'location' and 'commodity' keys.
If you cannot identify a location or commodity, leave the value as null.

CRITICAL RULE FOR LOCATION:
If the user mentions a route (e.g. "from Bangalore to Davangere" or "Bangalore to Davangere"), extract ONLY the origin city (e.g. "Bangalore"). Do not extract the full phrase.
If they just mention a single city (e.g. "in Bangalore"), extract that single city.

Example input: "Hi, I live in Tumkur and I want to buy ragi"
Example output: {{"location": "Tumkur", "commodity": "Ragi"}}

Example input: "what is the cost of wheat bangalore to davangere"
Example output: {{"location": "Bangalore", "commodity": "Wheat"}}
"""

    try:
        response = client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            response_format={"type": "json_object"},
            temperature=0.1
        )
        
        # Parse the JSON response
        result_text = response.choices[0].message.content
        return json.loads(result_text)
        
    except Exception as e:
        print(f"LLM Error: {e}")
        return None
