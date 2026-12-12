"""Typed shapes of pigeon's own data/state.json."""

from typing import TypedDict


class ChannelState(TypedDict):
    channel_id: str
    role_id: str
    webhook_id: str
    webhook_token: str
    avatar_url: str | None


class UserState(TypedDict):
    name: str
    default: bool  # gets the role of every newly created channel


class State(TypedDict):
    category_id: str | None
    channels: dict[str, ChannelState]
    users: dict[str, UserState]  # only members marked default
