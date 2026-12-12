"""
Notification channels: each one is a private text channel in the category, a role with the same
name that can see it, and a webhook that posts into it. Made on first use.
"""

import asyncio
import base64
import re
from pathlib import Path
from typing import Any

import aiohttp

from config import CATEGORY_NAME
from src import logutil
from src.core import store
from src.discord.client import MANAGE_WEBHOOKS, MEMBER, ROLE, VIEW_CHANNEL, Discord, DiscordError
from src.core.models import ChannelState, Notification, State
from src.discord.models import Overwrite, Webhook

logger = logutil.get_logger(__name__)

# Discord's own channel name rules, so the channel and the role end up with the exact same name
ID_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,99}$")
MAX_DISPLAY_NAME = 80
MAX_AVATAR = 8 * 1024 * 1024
# Webhooks get pigeon's icon unless the app sends its own
DEFAULT_AVATAR = "data:image/png;base64," + base64.b64encode((Path(__file__).parent / "avatar.png").read_bytes()).decode()
# Guards state.json and channel creation; one process only.
lock = asyncio.Lock()


def validate(body: Any) -> Notification:
    """Checks a /notify body or raises ValueError"""
    if not isinstance(body, dict):
        raise ValueError("body must be a JSON object")
    id_name, display_name = body.get("id_name"), body.get("display_name")
    content, avatar_url = body.get("content"), body.get("avatar_url")
    if not isinstance(id_name, str) or not ID_NAME.match(id_name):
        raise ValueError("id_name is required: lowercase letters, digits, - and _, at most 100")
    if not isinstance(display_name, str) or not 0 < len(display_name) <= MAX_DISPLAY_NAME:
        raise ValueError(f"display_name is required, at most {MAX_DISPLAY_NAME} characters")
    if not isinstance(content, dict) or not content:
        raise ValueError("content is required: a Discord webhook message object")
    if avatar_url is not None and (not isinstance(avatar_url, str) or not avatar_url.startswith(("http://", "https://"))):
        raise ValueError("avatar_url must start with http:// or https://")
    return Notification(id_name, display_name, content, avatar_url)


async def notify(dc: Discord, body: Any) -> str:
    """Validates and sends a /notify body; returns the channel name"""
    n = validate(body)
    # Notifications don't ping anyone unless the content asks for it.
    payload = {"allowed_mentions": {"parse": []}, **n.content, "username": n.display_name}
    for attempt in range(2):
        ch = await ensure_channel(dc, n.id_name, n.avatar_url, refresh=attempt > 0)
        hook: Webhook = {"id": ch["webhook_id"], "token": ch["webhook_token"]}
        try:
            await dc.execute_webhook(hook, payload)
            return n.id_name
        except DiscordError as e:
            if e.status != 404 or attempt > 0:
                raise
            logger.warning("Webhook or channel #%s is gone, recreating", n.id_name)
    raise AssertionError("unreachable")


async def ensure_category(dc: Discord, state: State) -> str:
    """ID of the category; found by name or created. Caller holds the lock and saves state."""
    categories = await dc.categories()
    category_id = state["category_id"]
    if category_id and any(c["id"] == category_id for c in categories):
        return category_id
    category = next((c for c in categories if c["name"].lower() == CATEGORY_NAME.lower()), None)
    if category is None:
        category = await dc.create_category(CATEGORY_NAME)
        logger.info("Created category %s", CATEGORY_NAME)
    state["category_id"] = category["id"]
    return category["id"]


async def ensure_channel(dc: Discord, name: str, avatar_url: str | None = None, refresh: bool = False) -> ChannelState:
    """Channel, role and webhook for name; creates what's missing. refresh skips the cached state."""
    async with lock:
        state = store.load()
        cached = state["channels"].get(name)
        if cached and not refresh:
            if avatar_url and avatar_url != cached["avatar_url"] and (avatar := await _fetch_avatar(dc, avatar_url)):
                await dc.edit_webhook_avatar(cached["webhook_id"], avatar)
                cached["avatar_url"] = avatar_url
                store.save(state)
            return cached

        category_id = await ensure_category(dc, state)
        role = next((r for r in await dc.roles() if r["name"] == name), None)
        if role is None:
            role = await dc.create_role(name)
            logger.info("Created role %s", name)
        view: Overwrite = {"id": role["id"], "type": ROLE, "allow": str(VIEW_CHANNEL)}
        channel = next((c for c in await dc.channels(category_id) if c["name"] == name), None)
        created = channel is None
        if channel is None:
            me = await dc.me()
            channel = await dc.create_channel(name, category_id, [
                {"id": dc.guild_id, "type": ROLE, "deny": str(VIEW_CHANNEL)},  # @everyone's role id is the guild id
                view,
                {"id": me["id"], "type": MEMBER, "allow": str(VIEW_CHANNEL | MANAGE_WEBHOOKS)},
            ])
            logger.info("Created #%s", name)
        else:
            await dc.set_overwrite(channel["id"], view)

        avatar = await _fetch_avatar(dc, avatar_url) if avatar_url else None
        hook = None if created else next((h for h in await dc.webhooks(channel["id"]) if h.get("token")), None)
        if hook and avatar:
            await dc.edit_webhook_avatar(hook["id"], avatar)
        if hook is None:
            hook = await dc.create_webhook(channel["id"], "Pigeon", avatar or DEFAULT_AVATAR)
            logger.info("Created webhook in #%s", name)

        if created:
            for user_id, user in state["users"].items():
                if user["default"]:
                    try:
                        await dc.add_role(user_id, role["id"])
                    except DiscordError as e:  # user left the server: the channel still works
                        logger.warning("Giving %s the role %s failed: %s", user["name"], name, e)

        state["channels"][name] = {
            "channel_id": channel["id"],
            "role_id": role["id"],
            "webhook_id": hook["id"],
            "webhook_token": hook.get("token", ""),
            "avatar_url": avatar_url if avatar else None,
        }
        store.save(state)
        return state["channels"][name]


async def set_auto_assign(user_id: str, name: str, on: bool) -> None:
    """Whether a member gets every new channel; off forgets them"""
    async with lock:
        state = store.load()
        if on:
            state["users"][user_id] = {"name": name, "default": True}
        else:
            state["users"].pop(user_id, None)
        store.save(state)


async def _fetch_avatar(dc: Discord, url: str) -> str | None:
    """Image at url as the data URI Discord wants; None (and a warning) if it can't be had"""
    try:
        async with dc.session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as res:
            if not res.ok:
                raise ValueError(f"status {res.status}")
            if not res.content_type.startswith("image/"):
                raise ValueError(f"not an image but {res.content_type}")
            if (res.content_length or 0) > MAX_AVATAR:
                raise ValueError("larger than 8 MB")
            data = await res.read()
            if len(data) > MAX_AVATAR:
                raise ValueError("larger than 8 MB")
    except (aiohttp.ClientError, TimeoutError, ValueError) as e:
        logger.warning("Avatar %s skipped: %s", url, e)
        return None
    return f"data:{res.content_type};base64,{base64.b64encode(data).decode()}"
