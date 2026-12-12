"""
HTTP server: POST /notify for apps, and the web UI (/, /api/...) to manage who gets which channel.
POST /notify
  {"id_name": "homie-backup", "display_name": "Homie Backup", "content": {<webhook message>}, "avatar_url"?}
"""

import hashlib
import hmac
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

import aiohttp
from aiohttp import web

from config import BOT_TOKEN, GUILD_ID, UI_PASSWORD
from src import logutil
from src.core import pigeon, store
from src.discord.client import Discord, DiscordError

logger = logutil.get_logger(__name__)

DC = web.AppKey("dc", Discord)
STATIC = Path(__file__).parent / "static"
COOKIE = "pigeon_session"
# Changing UI_PASSWORD logs everyone out.
SESSION = hmac.new(UI_PASSWORD.encode(), b"pigeon-session", hashlib.sha256).hexdigest()
routes = web.RouteTableDef()


@routes.post("/notify")
async def notify(request: web.Request) -> web.Response:
    try:
        body = await request.json()
    except ValueError:
        return web.json_response({"error": "body must be JSON"}, status=400)
    try:
        channel = await pigeon.notify(request.app[DC], body)
    except ValueError as e:
        return web.json_response({"error": str(e)}, status=400)
    except DiscordError as e:
        logger.error("Notify failed: %s", e)
        # Discord's 400 means the content was invalid: the caller's fault, so tell them why.
        if e.status == 400:
            return web.json_response({"error": f"discord rejected content: {e}"}, status=400)
        return web.json_response({"error": "discord failed"}, status=502)
    except aiohttp.ClientError as e:
        logger.error("Notify failed: %s", e)
        return web.json_response({"error": "discord failed"}, status=502)
    logger.info("Sent to #%s", channel)
    return web.Response(status=204)


# web UI


@routes.get("/")
async def index(request: web.Request) -> web.FileResponse:
    return web.FileResponse(STATIC / "ui.html")


@routes.get("/icon.svg")
async def icon(request: web.Request) -> web.FileResponse:
    return web.FileResponse(STATIC / "icon.svg")


@routes.get("/login")
async def login_page(request: web.Request) -> web.FileResponse:
    return web.FileResponse(STATIC / "login.html")


@routes.post("/login")
async def login(request: web.Request) -> web.Response:
    form = await request.post()
    if not hmac.compare_digest(str(form.get("password", "")), UI_PASSWORD):
        raise web.HTTPFound("/login?wrong")
    res = web.HTTPFound("/")
    res.set_cookie(COOKIE, SESSION, httponly=True, samesite="Strict", max_age=60 * 60 * 24 * 90)
    raise res


@routes.post("/logout")
async def logout(request: web.Request) -> web.Response:
    res = web.HTTPFound("/login")
    res.del_cookie(COOKIE)
    raise res


@routes.get("/api/state")
async def state(request: web.Request) -> web.Response:
    """Everything the grid needs, read live from Discord"""
    dc = request.app[DC]
    st = store.load()
    channels = await dc.channels(st["category_id"]) if st["category_id"] else []
    roles = {r["name"]: r["id"] for r in await dc.roles()}
    guild = await dc.guild()
    icon = guild.get("icon")
    try:
        members = await dc.members()
    except DiscordError as e:
        logger.error("Listing members failed (is the Server Members Intent on?): %s", e)
        return web.json_response({"error": "Listing server members failed. Turn on the Server Members Intent for the bot."}, status=502)
    users = [
        {
            "id": m["user"]["id"],
            "name": m.get("nick") or m["user"].get("global_name") or m["user"]["username"],
            "default": st["users"].get(m["user"]["id"], {"default": False})["default"],
            "roles": m["roles"],
        }
        for m in members
        if not m["user"].get("bot")
    ]
    return web.json_response({
        "guild": {"name": guild["name"], "icon_url": f"https://cdn.discordapp.com/icons/{guild['id']}/{icon}.png?size=64" if icon else None},
        "channels": sorted(({"name": c["name"], "role_id": roles.get(c["name"])} for c in channels), key=lambda c: c["name"] or ""),
        "users": sorted(users, key=lambda u: str(u["name"]).lower()),
    })


async def _json(request: web.Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except ValueError:
        raise web.HTTPBadRequest(text="body must be JSON")
    if not isinstance(body, dict):
        raise web.HTTPBadRequest(text="body must be a JSON object")
    return body


@routes.patch("/api/users/{user_id}")
async def set_default(request: web.Request) -> web.Response:
    body = await _json(request)
    default, name = body.get("default"), body.get("name")
    user_id = request.match_info["user_id"]
    if not isinstance(default, bool) or not isinstance(name, str) or not user_id.isdigit():
        raise web.HTTPBadRequest(text="default (true or false) and name are required")
    async with pigeon.lock:
        st = store.load()
        if default:
            st["users"][user_id] = {"name": name, "default": True}
        else:
            st["users"].pop(user_id, None)
        store.save(st)
    return web.Response(status=204)


@routes.put("/api/users/{user_id}/channels/{name}")
@routes.delete("/api/users/{user_id}/channels/{name}")
async def toggle_channel(request: web.Request) -> web.Response:
    dc, user_id, name = request.app[DC], request.match_info["user_id"], request.match_info["name"]
    if not pigeon.ID_NAME.match(name):
        raise web.HTTPBadRequest(text="bad channel name")
    try:
        ch = await pigeon.ensure_channel(dc, name)  # makes the role if the channel was created by hand
        if request.method == "PUT":
            await dc.add_role(user_id, ch["role_id"])
        else:
            await dc.remove_role(user_id, ch["role_id"])
    except DiscordError as e:
        logger.error("Changing %s on #%s failed: %s", user_id, name, e)
        raise web.HTTPBadGateway(text=f"Discord: {e}")
    return web.Response(status=204)


@web.middleware
async def auth(request: web.Request, handler: Callable[[web.Request], Awaitable[web.StreamResponse]]) -> web.StreamResponse:
    """With UI_PASSWORD set, everything but /notify, /login and the icon needs the session cookie"""
    if not UI_PASSWORD or request.path in ("/notify", "/login", "/icon.svg"):
        return await handler(request)
    if hmac.compare_digest(request.cookies.get(COOKIE, ""), SESSION):
        return await handler(request)
    if request.path.startswith("/api/"):
        raise web.HTTPUnauthorized(text="log in again")
    raise web.HTTPFound("/login")


async def _discord(app: web.Application) -> AsyncIterator[None]:
    async with Discord(BOT_TOKEN, GUILD_ID) as dc:
        app[DC] = dc
        yield


def app() -> web.Application:
    application = web.Application(middlewares=[auth])
    application.add_routes(routes)
    application.cleanup_ctx.append(_discord)
    return application
