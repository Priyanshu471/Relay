# Setup Guide for Continuity Chat

This guide covers the requirements and steps to run the Continuity Chat project locally.

## Prerequisites

Ensure you have the following installed:

- **Python 3.9+**
- **pip** (Python package manager)
- **Node.js & npm** (optional, for Playwright script development)
- **Git**
- **ngrok** (for local tunneling) - [Download](https://ngrok.com/download)

## API Keys Required

You will need the following API keys and tokens:

1.  **Google Gemini API Key** (`GOOGLE_API_KEY`): Used for the AI agent logic.
    - Get it from the [Google AI Studio](https://makersuite.google.com/app/apikey).
2.  **E2B API Key** (`E2B_API_KEY`): Used for the cloud sandbox environments.
    - Sign up at [E2B](https://e2b.dev/).
3.  **Telegram Bot Token** (`TELEGRAM_BOT_TOKEN`): Used for the Telegram interface.
    - Talk to [@BotFather](https://t.me/BotFather) on Telegram to create a new bot and get the token.
4.  **Encryption Key** (`ENCRYPTION_KEY`): A 32-byte URL-safe base64-encoded key for encrypting user credentials.
    - Generate one using python: `from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())`

## Installation

1.  **Clone the repository:**

    ```bash
    git clone <your-repo-url>
    cd continuity-chat
    ```

2.  **Create and activate a virtual environment (recommended):**

    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows: venv\Scripts\activate
    ```

3.  **Install dependencies:**

    ```bash
    pip install -r requirements.txt
    ```

    _(Note: This install script will also install Playwright browsers if included in requirements command, otherwise run `playwright install`)_

4.  **Set up environment variables:**
    - Rename `.env.example` to `.env`.
    - Fill in your API keys in the `.env` file.

    ```bash
    cp .env.example .env
    # Edit .env with your keys
    ```

## Running the Application

1.  **Start the FastAPI Server:**
    This handles the Telegram webhook and the agent logic.

    ```bash
    uvicorn main:app --reload
    ```

    The server will start at `http://127.0.0.1:8000`.

2.  **Set up Telegram Webhook:**
    You need to expose your local server to the internet so Telegram can reach it.
    - Use **ngrok** (or similar tool):
      ```bash
      ngrok http 8000
      ```
    - Copy the HTTPS URL provided by ngrok (e.g., `https://abc1-23-45.ngrok-free.app`).
    - Set the webhook (run once):
      ```bash
      curl "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook?url=<YOUR_NGROK_URL>/webhooks/telegram"
      ```
3.  **Docs**
    You can find the API swagger docs at `/docs`.

## Usage

1. Open your bot in Telegram.
2. Send `/start` to begin.
3. Provide your **GitHub Personal Access Token (PAT)** when prompted (it will be encrypted).
4. Use `/repos` to select a repository.
5. Send coding tasks and approve plans!

## Troubleshooting

- **Telegram Timeout:** If the bot doesn't reply instantly, check your server logs. The agent runs in the background.
- **Permission Errors:** Ensure your GitHub PAT has `repo` (Full control of private repositories) scope.
- **E2B Sandbox Errors:** Verify your E2B API Key is active.
