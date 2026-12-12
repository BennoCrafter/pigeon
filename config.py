"""Settings, all from the environment (.env locally, env_file in compose)."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

"Bot in the server with Manage Channels, Manage Roles and Manage Webhooks"
BOT_TOKEN = os.environ.get("DISCORD_BOT_TOKEN", "")

"Server the bot works in"
GUILD_ID = os.environ.get("DISCORD_GUILD_ID", "")

"Category notification channels are created in; found or created by name"
CATEGORY_NAME = os.environ.get("CATEGORY_NAME", "minibob")

"Optional: password for the web UI; unset means no login"
UI_PASSWORD = os.environ.get("UI_PASSWORD", "")

PORT = int(os.environ.get("PORT", "8080"))
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
