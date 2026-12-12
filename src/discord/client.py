"""Typed client for the parts of Discord's REST API pigeon needs, authenticated as the bot."""

import asyncio
from types import TracebackType
from typing import Any, Self

import aiohttp

from src import logutil
from src.discord.models import Channel, Guild, Member, Overwrite, Role, User, Webhook

logger = logutil.get_logger(__name__)

API = "https://discord.com/api/v10"
TEXT, CATEGORY = 0, 4  # channel types
VIEW_CHANNEL, MANAGE_WEBHOOKS = 1 << 10, 1 << 29
ROLE, MEMBER = 0, 1  # permission overwrite target types


class DiscordError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"{status} {message}")
        self.status = status


class Discord:
    """One guild's REST API. Use as `async with Discord(token, guild_id) as dc:`"""

    def __init__(self, token: str, guild_id: str) -> None:
        self.guild_id = guild_id
        self._headers = {"Authorization": f"Bot {token}"}
        self._session: aiohttp.ClientSession | None = None

    async def __aenter__(self) -> Self:
        self._session = aiohttp.ClientSession()
        return self

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        await self.session.close()

    @property
    def session(self) -> aiohttp.ClientSession:
        if self._session is None:
            raise RuntimeError("use Discord as an async context manager")
        return self._session

    async def _request(self, method: str, path: str, body: Any = None, auth: bool = True) -> Any:
        for _ in range(3):
            headers = self._headers if auth else {}
            async with self.session.request(method, API + path, json=body, headers=headers) as res:
                if res.status == 429:
                    retry = float((await res.json()).get("retry_after", 1))
                    logger.warning("Rate limited on %s %s, retrying in %.1fs", method, path, retry)
                    await asyncio.sleep(retry)
                    continue
                if not res.ok:
                    raise DiscordError(res.status, f"{method} {path}: {await res.text()}")
                return None if res.status == 204 else await res.json()
        raise DiscordError(429, f"{method} {path}: still rate limited")

    # listing

    async def me(self) -> User:
        return await self._request("GET", "/users/@me")

    async def guilds(self) -> list[Guild]:
        """Every server the bot is in"""
        return await self._request("GET", "/users/@me/guilds")

    async def guild(self) -> Guild:
        """This server"""
        return await self._request("GET", f"/guilds/{self.guild_id}")

    async def _all_channels(self) -> list[Channel]:
        return await self._request("GET", f"/guilds/{self.guild_id}/channels")

    async def categories(self) -> list[Channel]:
        return [c for c in await self._all_channels() if c["type"] == CATEGORY]

    async def channels(self, category_id: str | None = None) -> list[Channel]:
        """Text channels, optionally only those in one category"""
        return [
            c
            for c in await self._all_channels()
            if c["type"] == TEXT and (category_id is None or c.get("parent_id") == category_id)
        ]

    async def roles(self) -> list[Role]:
        return await self._request("GET", f"/guilds/{self.guild_id}/roles")

    async def members(self) -> list[Member]:
        """Needs the Server Members Intent turned on for the bot"""
        # shortcut: first 1000 members only, page with `after` if the server ever gets bigger
        return await self._request("GET", f"/guilds/{self.guild_id}/members?limit=1000")

    async def webhooks(self, channel_id: str) -> list[Webhook]:
        return await self._request("GET", f"/channels/{channel_id}/webhooks")

    # creating

    async def create_category(self, name: str) -> Channel:
        return await self._request("POST", f"/guilds/{self.guild_id}/channels", {"name": name, "type": CATEGORY})

    async def create_channel(
        self, name: str, category_id: str | None = None, overwrites: list[Overwrite] | None = None
    ) -> Channel:
        body = {"name": name, "type": TEXT, "parent_id": category_id, "permission_overwrites": overwrites or []}
        return await self._request("POST", f"/guilds/{self.guild_id}/channels", body)

    async def create_role(self, name: str) -> Role:
        return await self._request("POST", f"/guilds/{self.guild_id}/roles", {"name": name})

    async def create_webhook(self, channel_id: str, name: str, avatar: str | None = None) -> Webhook:
        return await self._request("POST", f"/channels/{channel_id}/webhooks", {"name": name, "avatar": avatar})

    # changing

    async def set_overwrite(self, channel_id: str, overwrite: Overwrite) -> None:
        body = {k: v for k, v in overwrite.items() if k != "id"}
        await self._request("PUT", f"/channels/{channel_id}/permissions/{overwrite['id']}", body)

    async def edit_webhook_avatar(self, webhook_id: str, avatar: str | None) -> None:
        await self._request("PATCH", f"/webhooks/{webhook_id}", {"avatar": avatar})

    async def add_role(self, user_id: str, role_id: str) -> None:
        await self._request("PUT", f"/guilds/{self.guild_id}/members/{user_id}/roles/{role_id}")

    async def remove_role(self, user_id: str, role_id: str) -> None:
        await self._request("DELETE", f"/guilds/{self.guild_id}/members/{user_id}/roles/{role_id}")

    async def execute_webhook(self, webhook: Webhook, payload: dict[str, Any]) -> None:
        """Posts with the webhook's own token; no bot auth needed"""
        # without with_components Discord drops `components`, so layout (components v2) messages would fail
        path = f"/webhooks/{webhook['id']}/{webhook.get('token', '')}?with_components=true"
        await self._request("POST", path, payload, auth=False)
