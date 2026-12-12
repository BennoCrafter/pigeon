import sys

from aiohttp import web

import config
from src import logutil
from src.web import server

logger = logutil.get_logger("main.py")

missing = [k for k, v in (("DISCORD_BOT_TOKEN", config.BOT_TOKEN), ("DISCORD_GUILD_ID", config.GUILD_ID)) if not v]
if missing:
    logger.critical("%s not set. Cannot continue", ", ".join(missing))
    sys.exit(1)
if not config.UI_PASSWORD:
    logger.warning("UI_PASSWORD not set: the web UI is open to anyone who can reach port %s", config.PORT)

logger.info("Listening on port %s", config.PORT)
logger.info(f"Open http://localhost:{config.PORT}")
web.run_app(server.app(), port=config.PORT, access_log=None, print=None)
