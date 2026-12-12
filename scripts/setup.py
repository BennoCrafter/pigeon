"""
Finds or creates the category notification channels go in and lists what the bot sees.
Optional: /notify does the same on first use. Inside the container:
  docker compose exec pigeon-notify python -m scripts.setup
Set CATEGORY_NAME (default minibob) to use another category.
"""

import asyncio
import sys

from config import BOT_TOKEN, CATEGORY_NAME, GUILD_ID
from src.core import pigeon, store
from src.discord.client import Discord, DiscordError


async def main() -> None:
    async with Discord(BOT_TOKEN, GUILD_ID) as dc:
        print("Servers the bot is in:")
        for guild in await dc.guilds():
            print(f"  {guild['name']} ({guild['id']}){'  <- this one' if guild['id'] == GUILD_ID else ''}")
        async with pigeon.lock:
            state = store.load()
            category_id = await pigeon.ensure_category(dc, state)
            store.save(state)
        print(f"Category {CATEGORY_NAME}: {category_id}")
        for channel in await dc.channels(category_id):
            print(f"  #{channel['name']}")


try:
    asyncio.run(main())
except DiscordError as e:
    sys.exit(str(e))
