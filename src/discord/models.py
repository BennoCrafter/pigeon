"""Typed shapes of what Discord's REST API returns."""

from typing import NotRequired, TypedDict

class Guild(TypedDict):
    id: str
    name: str
    icon: NotRequired[str | None]  # hash for cdn.discordapp.com/icons/{id}/{icon}.png


class Channel(TypedDict):
    id: str
    name: str
    type: int
    parent_id: NotRequired[str | None]


class Role(TypedDict):
    id: str
    name: str


class User(TypedDict):
    id: str
    username: str
    global_name: NotRequired[str | None]
    bot: NotRequired[bool]


class Member(TypedDict):
    user: User
    nick: NotRequired[str | None]
    roles: list[str]


class Webhook(TypedDict):
    id: str
    token: NotRequired[str]


class Overwrite(TypedDict):
    id: str
    type: int
    allow: NotRequired[str]
    deny: NotRequired[str]
