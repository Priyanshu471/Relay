# Continuity Chat

A headless AI coding agent system that allows users to control an autonomous coding agent via a Telegram Bot while away from their computer.

## 🚀 Features

- **Telegram Bot Interface**: Control your coding agent remotely via Telegram
- **E2B Sandbox**: Isolated code execution environment for safety
- **LangGraph Agent**: Intelligent agent with planning, coding, and review phases
- **Session Management**: Track multiple coding sessions with state persistence
- **API Key Encryption**: Secure storage of GitHub PAT and Gemini API keys
- **Context Awareness**: Maintain file context across sessions
- **Playwright Integration**: Visual previews and browser automation

## 📋 Tech Stack

- **Backend**: Python 3.10+, FastAPI (Asynchronous)
- **Database**: SQLite (using SQLAlchemy + Pydantic)
- **Agent Framework**: LangGraph + LangChain
- **Sandbox Environment**: E2B Code Interpreter SDK
- **Interface**: python-telegram-bot
- **Tooling**: Playwright (for visual previews)

## 🛠️ Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Install Playwright Browsers

```bash
playwright install chromium
```

### 3. Environment Configuration

Copy `.env.example` to `.env` and fill in your API keys:

```bash
cp .env.example .env
```

Required environment variables:

- `TELEGRAM_BOT_TOKEN`: Your Telegram bot token from @BotFather
- `GOOGLE_API_KEY`: Google Gemini API key
- `E2B_API_KEY`: E2B sandbox API key
- `ENCRYPTION_KEY`: 32-byte key for encrypting user tokens (will auto-generate if missing)

### 4. Run the Application

```bash
uvicorn main:app --reload
```

The API will be available at `http://localhost:8000`

## 📚 API Documentation

Once running, visit:

- **Interactive Docs**: http://localhost:8000/docs
- **Alternative Docs**: http://localhost:8000/redoc

### Key Endpoints

#### Authentication

- `POST /auth/register` - Register a new user
- `GET /auth/user/{telegram_id}` - Get user information
- `PUT /auth/user/{telegram_id}/keys` - Update API keys
- `DELETE /auth/user/{telegram_id}` - Delete user account

#### Sessions

- `POST /session/start` - Start a new coding session
- `GET /session/{session_id}` - Get session details
- `PUT /session/{session_id}` - Update session status
- `DELETE /session/{session_id}` - Stop session
- `POST /session/context/add` - Add file to context
- `GET /session/context/{session_id}` - Get context files

#### Webhook

- `POST /webhook/telegram` - Telegram webhook listener
- `GET /webhook/health` - Webhook health check

## 🏗️ Project Structure

```
continuity-chat/
├── .env.example            # Environment template
├── requirements.txt        # Python dependencies
├── main.py                 # FastAPI entry point
├── database.py             # Database setup
├── models.py               # SQLAlchemy models
├── schemas.py              # Pydantic schemas
├── encryption.py           # Key encryption utilities
├── routers/
│   ├── auth.py             # Authentication endpoints
│   ├── session.py          # Session management
│   └── webhook.py          # Telegram webhook
├── agent/
│   ├── graph.py            # LangGraph StateGraph
│   ├── tools.py            # E2B & Playwright tools
│   └── prompts.py          # System prompts
└── sandbox_scripts/
    └── screenshot.js       # Playwright screenshot script
```

## 🤖 Agent Workflow

The agent follows a state-based workflow:

1. **START**: Initialize agent and load context
2. **PLANNING**: Analyze requirements and design solution
3. **CODING**: Implement the planned solution
4. **REVIEW**: Validate implementation
5. **ERROR_HANDLER**: Handle and recover from errors

Agent states:

- `IDLE`: No active task
- `PLANNING`: Designing solution approach
- `CODING`: Actively writing code
- `PAUSED`: Waiting for user input

## 🔐 Security

- API keys are encrypted using Fernet (symmetric encryption)
- Sandboxed code execution via E2B
- SQLite database with proper relationship management
- CORS middleware configured (adjust for production)

## 📝 Database Schema

### Users

- Stores Telegram user info and encrypted API keys
- One-to-many relationship with sessions

### Active Sessions

- Tracks coding sessions with UUID
- Links to E2B sandbox IDs
- Maintains session state

### Context Files

- Stores file paths relevant to each session
- Helps maintain context across conversations

## 🚧 Next Steps

The basic infrastructure is complete. To make this fully functional:

1. **Telegram Bot Integration**:
   - Set up bot webhook or polling
   - Implement message handlers
   - Add command parsing

2. **Agent Enhancement**:
   - Connect LangGraph to Gemini model
   - Implement tool calling
   - Add GitHub integration

3. **E2B Integration**:
   - Auto-create sandboxes on session start
   - Clean up sandboxes on session end
   - File synchronization

4. **Testing**:
   - Unit tests for routers
   - Integration tests for agent
   - End-to-end testing

## 📄 License

MIT License - Feel free to use and modify as needed.

## 🤝 Contributing

Contributions welcome! Please open an issue or PR.
