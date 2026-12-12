"""Typed shapes of pigeon's own data/state.json, and of a /notify request."""

from typing import Any, NamedTuple, TypedDict


class ChannelState(TypedDict):
    channel_id: str
    role_id: str
    webhook_id: str
    webhook_token: str
    avatar_url: str | None


class UserState(TypedDict):
    name: str
    default: bool  # auto-assign: gets the role of every newly created channel


class State(TypedDict):
    category_id: str | None
    channels: dict[str, ChannelState]
    users: dict[str, UserState]


class Notification(NamedTuple):
    id_name: str
    display_name: str
    content: dict[str, Any]
    avatar_url: str | None
