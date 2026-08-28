from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.endpoints import webhook

app = FastAPI(title="Mandi AI Chatbot API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(webhook.router, tags=["whatsapp"])

@app.get("/")
async def root():
    return {"message": "Mandi AI Chatbot Backend is running!"}
