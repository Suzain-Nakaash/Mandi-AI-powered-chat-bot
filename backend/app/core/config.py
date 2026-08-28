from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    AGMARKNET_API_KEY: str
    AGMARKNET_RESOURCE_ID: str
    ORS_API_KEY: str = ""
    OPENROUTER_API_KEY: str
    
    DATABASE_URL: str
    
    WHATSAPP_TOKEN: str
    WHATSAPP_VERIFY_TOKEN: str
    WHATSAPP_PHONE_NUMBER_ID: str

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
