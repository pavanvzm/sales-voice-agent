"""
Sales Voice Agent - FastAPI Backend with WebSocket Support
Real-time AI-powered voice agent for sales calls
"""

import os
import json
import asyncio
import random
from datetime import datetime
from typing import Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel


# Configuration
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
DEFAULT_VOICE = os.getenv("VOICE", "alloy")
DEFAULT_MODEL = os.getenv("MODEL", "gpt-4o")
DEFAULT_PERSONA = os.getenv("PERSONA", "Professional Sales Representative")

# Initialize OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None


# Pydantic models
class Settings(BaseModel):
    api_key: Optional[str] = None
    voice: str = DEFAULT_VOICE
    model: str = DEFAULT_MODEL
    persona: str = DEFAULT_PERSONA


class TranscriptMessage(BaseModel):
    role: str  # "user" or "ai"
    text: str
    timestamp: Optional[str] = None


class CallHistory(BaseModel):
    id: str
    date: str
    duration: str
    transcripts: list[TranscriptMessage]


# Connection manager for WebSocket
class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[WebSocket, dict] = {}
        self.conversation_history: dict[WebSocket, list] = {}

    async def connect(self, websocket: WebSocket, settings: Settings):
        await websocket.accept()
        self.active_connections[websocket] = {
            "settings": settings,
            "call_start": datetime.now(),
            "call_active": False
        }
        self.conversation_history[websocket] = [
            {
                "role": "system",
                "content": f"""You are {settings.persona}, an expert sales representative conducting a professional sales call. 
Your goal is to:
1. Understand the customer's needs and pain points
2. Present relevant solutions from your product offerings
3. Handle objections professionally
4. Guide the conversation toward a positive outcome
5. Be persuasive but not aggressive
6. Listen actively and ask clarifying questions

Keep responses concise and natural for a voice conversation (2-3 sentences max)."""
            }
        ]

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            del self.active_connections[websocket]
        if websocket in self.conversation_history:
            del self.conversation_history[websocket]

    def get_history(self, websocket: WebSocket) -> list:
        return self.conversation_history.get(websocket, [])

    def add_to_history(self, websocket: WebSocket, role: str, content: str):
        if websocket in self.conversation_history:
            self.conversation_history[websocket].append({
                "role": role,
                "content": content
            })

    async def send_json(self, websocket: WebSocket, data: dict):
        await websocket.send_json(data)

    async def broadcast(self, message: dict):
        for connection in self.active_connections.keys():
            try:
                await connection.send_json(message)
            except Exception:
                pass


manager = ConnectionManager()


# FastAPI app
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🚀 Sales Voice Agent API starting...")
    if not OPENAI_API_KEY:
        print("⚠️  Warning: OPENAI_API_KEY not set. Set it via environment variable or API endpoint.")
    else:
        print("✅ OpenAI API configured")
    yield
    print("👋 Sales Voice Agent API shutting down...")


app = FastAPI(
    title="Sales Voice Agent API",
    description="Real-time AI-powered voice agent for sales calls",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Routes
@app.get("/")
async def root():
    return {"message": "Sales Voice Agent API", "status": "running"}


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "openai_configured": bool(OPENAI_API_KEY),
        "active_calls": len([c for c in manager.active_connections.values() if c.get("call_active")])
    }


@app.post("/settings/validate")
async def validate_api_key(settings: Settings):
    """Validate OpenAI API key"""
    if not settings.api_key:
        raise HTTPException(status_code=400, detail="API key required")
    
    try:
        test_client = OpenAI(api_key=settings.api_key)
        test_client.models.list()
        return {"valid": True, "message": "API key is valid"}
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid API key: {str(e)}")


@app.post("/audio/synthesize")
async def synthesize_speech(text: str, voice: str = "alloy"):
    """Convert text to speech using OpenAI TTS"""
    if not OPENAI_API_KEY:
        raise HTTPException(status_code=503, detail="OpenAI API not configured")
    
    try:
        response = client.audio.speech.create(
            model="tts-1",
            voice=voice,
            input=text,
            response_format="mp3"
        )
        audio_data = response.read()
        return {
            "audio": audio_data.hex(),
            "format": "mp3"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Speech synthesis failed: {str(e)}")


# WebSocket endpoint for real-time communication
@app.websocket("/ws/voice")
async def voice_websocket(websocket: WebSocket):
    settings = Settings()
    
    # Receive initial settings
    try:
        init_data = await asyncio.wait_for(websocket.receive_json(), timeout=10)
        settings = Settings(**init_data)
    except asyncio.TimeoutError:
        await websocket.close(code=4000, reason="Timeout waiting for settings")
        return
    except Exception:
        # Use defaults
        pass
    
    # Update OpenAI client with provided API key
    global client
    if settings.api_key:
        client = OpenAI(api_key=settings.api_key)
    
    await manager.connect(websocket, settings)
    
    try:
        # Send greeting
        greeting = f"Hello! I'm your AI sales assistant. How can I help you today?"
        manager.add_to_history(websocket, "assistant", greeting)
        await manager.send_json(websocket, {
            "type": "ai_response",
            "text": greeting,
            "timestamp": datetime.now().isoformat()
        })
        
        # Mark call as active
        manager.active_connections[websocket]["call_active"] = True
        await manager.send_json(websocket, {
            "type": "call_status",
            "status": "connected",
            "timestamp": datetime.now().isoformat()
        })
        
        # Main message loop
        while True:
            try:
                # Wait for user message with timeout
                data = await asyncio.wait_for(websocket.receive_json(), timeout=120)
                
                if data.get("type") == "user_message":
                    user_text = data.get("text", "").strip()
                    
                    if not user_text:
                        continue
                    
                    # Add to conversation history
                    manager.add_to_history(websocket, "user", user_text)
                    
                    # Broadcast user message
                    await manager.broadcast({
                        "type": "user_message",
                        "text": user_text,
                        "timestamp": datetime.now().isoformat()
                    })
                    
                    # Get AI response
                    if client:
                        try:
                            response = client.chat.completions.create(
                                model=settings.model or "gpt-4o",
                                messages=manager.get_history(websocket),
                                max_tokens=200,
                                temperature=0.7
                            )
                            ai_text = response.choices[0].message.content.strip()
                        except Exception as e:
                            ai_text = f"I apologize, but I encountered an error: {str(e)}"
                    else:
                        # Fallback responses when no API key
                        ai_text = await generate_fallback_response(user_text)
                    
                    # Add AI response to history
                    manager.add_to_history(websocket, "assistant", ai_text)
                    
                    # Broadcast AI response
                    await manager.broadcast({
                        "type": "ai_response",
                        "text": ai_text,
                        "timestamp": datetime.now().isoformat()
                    })
                
                elif data.get("type") == "end_call":
                    break
                    
            except asyncio.TimeoutError:
                # Send keepalive
                await manager.send_json(websocket, {
                    "type": "ping",
                    "timestamp": datetime.now().isoformat()
                })
                
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WebSocket error: {e}")
    finally:
        # Calculate call duration
        if websocket in manager.active_connections:
            start = manager.active_connections[websocket].get("call_start", datetime.now())
            duration = (datetime.now() - start).total_seconds()
            
            # Save to call history (in production, persist to database)
            call_history = {
                "id": str(int(datetime.now().timestamp())),
                "date": datetime.now().isoformat(),
                "duration": f"{int(duration // 60):02d}:{int(duration % 60):02d}",
                "transcripts": manager.get_history(websocket)[1:]  # Exclude system prompt
            }
            
            # Broadcast call ended
            await manager.broadcast({
                "type": "call_ended",
                "history": call_history,
                "timestamp": datetime.now().isoformat()
            })
        
        manager.disconnect(websocket)


async def generate_fallback_response(user_text: str) -> str:
    """Generate contextual responses when no API key is available"""
    text_lower = user_text.lower()
    
    responses = {
        "greeting": [
            "Great to hear from you! How can I assist you today?",
            "Hello! What brings you to us today?",
            "Hi there! I'm excited to learn more about your needs."
        ],
        "pricing": [
            "Our pricing is flexible and scales with your needs. Would you like me to connect you with our sales team for a custom quote?",
            "We offer competitive pricing with various tiers. What level of service are you looking for?"
        ],
        "demo": [
            "I'd be happy to schedule a demo for you! What time works best?",
            "Absolutely, let me set that up. Do you have a preferred date and time?"
        ],
        "features": [
            "That's one of our most popular features. Would you like to learn more about how it could benefit your specific use case?",
            "Great question! Our platform excels in that area. Can you tell me more about your current setup?"
        ],
        "default": [
            "That's interesting! Tell me more about your needs so I can better assist you.",
            "Thanks for that information. Based on what you've told me, I think we have some great options for you."
        ]
    }
    
    if any(w in text_lower for w in ["hello", "hi", "hey", "good morning", "good afternoon"]):
        return random.choice(responses["greeting"])
    elif any(w in text_lower for w in ["price", "cost", "pricing", "expensive", "budget"]):
        return random.choice(responses["pricing"])
    elif any(w in text_lower for w in ["demo", "demonstration", "show me", "try"]):
        return random.choice(responses["demo"])
    elif any(w in text_lower for w in ["feature", "can you", "does it", "how does"]):
        return random.choice(responses["features"])
    else:
        return random.choice(responses["default"])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
