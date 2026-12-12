<p align="center"><img src="src/web/static/icon.svg" width="96" alt=""></p>

<h1 align="center">pigeon</h1>

<p align="center">Discord notifications for the home server, without handing every app a webhook URL.</p>

Your apps send a message to pigeon, and pigeon posts it to Discord. The first time an app sends something, pigeon makes a private channel for it, plus a role with the same name that can see that channel. You pick who gets which role in a small web UI.

## Setup

1. Create a bot in the [Discord Developer Portal](https://discord.com/developers/applications) and copy its token. Under **Bot**, turn on **Server Members Intent**.
2. Invite it to your server with the **Manage Channels**, **Manage Roles** and **Manage Webhooks** permissions. In the server's role list, drag the bot's role near the top so it can hand out the channel roles.
3. Run `cp .env.example .env`, fill it in, then start pigeon with `docker compose up -d --build`.

## Sending a notification

```sh
curl -X POST http://localhost:8080/notify \
  -H "Content-Type: application/json" \
  -d '{"id_name": "homie-backup", "display_name": "Homie Backup",
       "content": {"content": "All apps backed up"}}'
```

- `id_name`: the channel (and role) name. Lowercase letters, digits, `-` and `_`.
- `display_name`: who the message appears to come from.
- `content`: any [Discord webhook message](https://discord.com/developers/docs/resources/webhook#execute-webhook), so plain text, embeds, whatever you like. Nobody gets pinged unless you ask for it.
- `avatar_url` (optional): a picture for the channel's sender. Pigeon downloads it itself, so an address that only works inside your Docker network is fine.

From another container on the same machine, use `http://host.docker.internal:8080/notify`.

## Web UI

Open `http://localhost:8080/` to see every server member next to every channel. Tick a box and they get the role straight away. Switch on **Auto-assign** for someone, and they'll get every new channel automatically.

Set `UI_PASSWORD` in `.env` if the page shouldn't be open to everyone on your network.
