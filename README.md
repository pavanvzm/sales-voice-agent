# Sales Voice Agent

An AI-powered voice agent for sales calls with real-time AI responses.

## Features

- 📞 **Voice Call Interface** - Start/end calls with animated controls
- 🤖 **Real-time AI Responses** - OpenAI GPT-powered sales conversations
- 📝 **Speech-to-Text** - Browser-based speech recognition
- 📊 **Call History** - Persistent call logs with transcripts
- ⚙️ **Configurable Settings** - API keys, voice, model, and persona
- 🌐 **WebSocket Communication** - Real-time bi-directional communication
- 🎨 **Modern Dark UI** - Professional, responsive interface

## Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Frontend      │────▶│  FastAPI Backend │────▶│   OpenAI API    │
│   (index.html) │◀────│  (main.py)       │◀────│   (GPT/TTS)     │
│   WebSocket    │     │  WebSocket       │     │                 │
└─────────────────┘     └──────────────────┘     └─────────────────┘
```

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API Key

Set your OpenAI API key as an environment variable:
```bash
export OPENAI_API_KEY="sk-your-key-here"
```

Or enter it directly in the Settings panel in the UI.

### 3. Run the Server

```bash
python main.py
```

Or with uvicorn directly:
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 4. Open the Frontend

Navigate to `http://localhost:8000` in your browser.

For static hosting, serve the `index.html` file directly and configure the backend URL.

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | - | Your OpenAI API key |
| `VOICE` | `alloy` | Default TTS voice |
| `MODEL` | `gpt-4o` | Default AI model |
| `PERSONA` | `Professional Sales Representative` | AI agent persona |

### Settings Panel

- **API Key**: OpenAI API key for GPT/TTS
- **Voice**: TTS voice (Alloy, Echo, Fable, Onyx, Nova, Shimmer)
- **Model**: AI model (GPT-4o, GPT-4o Mini, GPT-4 Turbo)
- **Persona**: Custom agent personality description

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | API info |
| `/health` | GET | Health check |
| `/ws/voice` | WS | WebSocket for real-time voice calls |
| `/settings/validate` | POST | Validate API key |
| `/audio/synthesize` | POST | Text-to-speech |

## WebSocket Protocol

Connect to `/ws/voice` with settings:
```json
{
  "api_key": "sk-...",
  "voice": "alloy",
  "model": "gpt-4o",
  "persona": "Sales Representative"
}
```

Message types:
- `user_message` - Send transcribed speech
- `ai_response` - Receive AI response
- `call_status` - Connection status updates
- `call_ended` - Call history on disconnect

## Deployment

### Docker

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["python", "main.py"]
```

### Production Considerations

1. Use HTTPS/WSS for secure WebSocket connections
2. Store API keys securely (environment variables, secrets manager)
3. Add rate limiting for API endpoints
4. Implement authentication for the web interface
5. Add database for persistent call history
