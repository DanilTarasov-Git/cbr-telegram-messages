import argparse
import asyncio
import base64
import csv
import importlib.util
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse

try:
    from telethon import TelegramClient
    from telethon.network.connection import (
        ConnectionHttp,
        ConnectionTcpAbridged,
        ConnectionTcpFull,
        ConnectionTcpIntermediate,
        ConnectionTcpObfuscated,
    )
except ImportError as exc:
    raise SystemExit(
        "Telethon is not installed. Run: pip install telethon"
    ) from exc


DEFAULT_CHANNELS_FILE = Path("configs/channels.txt")
DEFAULT_OUTPUT_DIR = Path("data/raw/telegram_json/new")
SESSION_FILE = Path("configs/telegram_downloader")
LOG_FILE = Path("logs/download_log.csv")
DATE_FROM = datetime(2023, 6, 1, tzinfo=timezone.utc)
DATE_TO = datetime(2024, 9, 1, tzinfo=timezone.utc)

LOG_COLUMNS = [
    "started_at",
    "finished_at",
    "status",
    "channel",
    "channel_id",
    "channel_name",
    "channel_type",
    "messages_count",
    "output_file",
    "error",
]

CONNECTION_TYPES = {
    "tcp-full": ConnectionTcpFull,
    "tcp-abridged": ConnectionTcpAbridged,
    "tcp-intermediate": ConnectionTcpIntermediate,
    "tcp-obfuscated": ConnectionTcpObfuscated,
    "http": ConnectionHttp,
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_log(row: dict):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    file_exists = LOG_FILE.exists()

    with LOG_FILE.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=LOG_COLUMNS)
        if not file_exists:
            writer.writeheader()
        writer.writerow({column: row.get(column, "") for column in LOG_COLUMNS})


def load_channels(channels_file: Path) -> list[str]:
    if not channels_file.exists():
        raise FileNotFoundError(f"Channels file not found: {channels_file}")

    channels = []
    for line in channels_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            channels.append(line)

    if not channels:
        raise ValueError(f"No channels found in {channels_file}")

    return channels


def get_required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Environment variable {name} is not set")
    return value


def parse_proxy_url(value: str | None):
    if not value:
        return None

    parsed = urlparse(value)
    scheme = parsed.scheme.lower()
    if scheme not in {"socks5", "socks4", "http"}:
        raise ValueError("Proxy must use socks5://, socks4:// or http:// scheme")

    if not parsed.hostname or not parsed.port:
        raise ValueError("Proxy URL must include host and port, e.g. socks5://127.0.0.1:1080")

    if not (
        importlib.util.find_spec("python_socks")
        or importlib.util.find_spec("socks")
    ):
        raise RuntimeError(
            "Proxy support requires PySocks or python-socks. "
            "Run: .\\.venv\\Scripts\\python.exe -m pip install PySocks"
        )

    username = unquote(parsed.username) if parsed.username else None
    password = unquote(parsed.password) if parsed.password else None

    return (scheme, parsed.hostname, parsed.port, True, username, password)


def build_client_kwargs(args) -> dict:
    proxy_url = args.proxy or os.getenv("TG_PROXY")
    proxy = parse_proxy_url(proxy_url)

    kwargs = {}

    if args.connection:
        kwargs["connection"] = CONNECTION_TYPES[args.connection]
        print(f"Using Telegram connection: {args.connection}")

    if args.timeout is not None:
        kwargs["timeout"] = args.timeout

    if args.connection_retries is not None:
        kwargs["connection_retries"] = args.connection_retries

    if args.retry_delay is not None:
        kwargs["retry_delay"] = args.retry_delay

    if proxy:
        kwargs["proxy"] = proxy
        print(f"Using Telegram proxy: {proxy_url}")

    if kwargs:
        print("Telegram client options:", sorted(kwargs))
    else:
        print("Telegram client options: legacy defaults")

    return kwargs


def safe_filename(channel: str) -> str:
    value = channel.strip().replace("https://t.me/", "").replace("http://t.me/", "")
    value = value.strip("@/").replace("/", "_")
    return value or "channel"


def format_datetime(value):
    if value is None:
        return None

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.isoformat()


def format_unixtime(value):
    if value is None:
        return None

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return str(int(value.timestamp()))


def format_reactions(message):
    if not message.reactions or not message.reactions.results:
        return []

    reactions = []
    for item in message.reactions.results:
        reaction = item.reaction
        emoticon = getattr(reaction, "emoticon", None)
        document_id = getattr(reaction, "document_id", None)

        reactions.append(
            {
                "reaction": emoticon or str(document_id or reaction),
                "count": item.count,
            }
        )

    return reactions


def format_peer_id(value):
    if value is None:
        return None

    text = str(value)
    return text or None


def get_reply_to_message_id(message):
    reply_to = getattr(message, "reply_to", None)
    return getattr(reply_to, "reply_to_msg_id", None)


def get_reply_to_peer_id(message):
    reply_to = getattr(message, "reply_to", None)
    return format_peer_id(getattr(reply_to, "reply_to_peer_id", None))


def get_replies_count(message):
    replies = getattr(message, "replies", None)
    return getattr(replies, "replies", None)


def _json_safe(obj):
    """Recursively turn a Telethon to_dict() output into a JSON-serialisable
    structure: datetime -> ISO string, bytes -> base64, TLObjects already came
    through to_dict() as plain dicts. Anything exotic falls back to str()."""
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, dict):
        return {key: _json_safe(value) for key, value in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(value) for value in obj]
    if isinstance(obj, datetime):
        return format_datetime(obj)
    if isinstance(obj, (bytes, bytearray)):
        return base64.b64encode(bytes(obj)).decode("ascii")
    return str(obj)


def raw_message_dict(message):
    """Loss-less dump of EVERY field the API returned for this message.

    `Message.to_dict()` recursively serialises the full TL object — peer ids,
    fwd_from, media, entities, reactions, reply_markup, restriction_reason,
    ttl_period, etc. We only post-process it to be JSON-safe. This is the
    source of truth; the flat keys below are convenience mirrors for the
    Telegram-Desktop-style schema that extract_posts.py consumes."""
    try:
        return _json_safe(message.to_dict())
    except Exception as exc:  # never let a serialisation edge-case drop a post
        return {"_": "RawDumpError", "error": str(exc)}


def peer_to_id(peer) -> str | None:
    """Numeric id out of a Peer{Channel,User,Chat} object (offline, no fetch)."""
    if peer is None:
        return None
    for attr in ("channel_id", "user_id", "chat_id"):
        value = getattr(peer, attr, None)
        if value is not None:
            return str(value)
    return format_peer_id(peer)


def extract_buttons(message) -> list:
    """Flatten inline keyboard buttons to {text, url, data}. Full markup is in
    the raw dump; inline link-buttons often carry the source-article URL."""
    rows = getattr(message, "buttons", None)
    if not rows:
        return []
    buttons = []
    for row in rows:
        for button in row or []:
            buttons.append(
                {
                    "text": getattr(button, "text", None),
                    "url": getattr(button, "url", None),
                    "data": _json_safe(getattr(button, "data", None)),
                }
            )
    return buttons


def extract_media(message) -> dict:
    """Flat media descriptors derived from Telethon helpers, mirroring the keys
    extract_posts.py reads (media_type/mime_type/file_*/photo/width/height/
    duration_seconds/poll). The exhaustive media object lives in `raw`."""
    media = getattr(message, "media", None)
    if media is None:
        return {}

    info = {"media_class": media.__class__.__name__}

    file = getattr(message, "file", None)
    if file is not None:
        info.update(
            {
                "mime_type": file.mime_type,
                "file_name": file.name,
                "file_size": file.size,
                "width": file.width,
                "height": file.height,
                "duration_seconds": file.duration,
            }
        )

    if message.photo is not None:
        info["media_type"] = "photo"
        info["photo"] = format_peer_id(getattr(message.photo, "id", None))
        info["photo_file_size"] = getattr(file, "size", None)
    elif message.video is not None:
        info["media_type"] = "video_file"
    elif message.voice is not None:
        info["media_type"] = "voice_message"
    elif message.audio is not None:
        info["media_type"] = "audio_file"
    elif message.sticker is not None:
        info["media_type"] = "sticker"
    elif message.poll is not None:
        info["media_type"] = "poll"
    elif message.web_preview is not None:
        info["media_type"] = "webpage"
    elif message.contact is not None:
        info["media_type"] = "contact"
    elif message.geo is not None:
        info["media_type"] = "geo"
    elif message.document is not None:
        info["media_type"] = "document"
    else:
        info["media_type"] = media.__class__.__name__

    poll = getattr(message, "poll", None)
    if poll is not None:
        inner = getattr(poll, "poll", None)
        question = getattr(inner, "question", None)
        answers = getattr(inner, "answers", None) or []
        info["poll"] = {
            "question": str(question) if question is not None else None,
            "answers": [str(getattr(a, "text", a)) for a in answers],
        }

    web = getattr(message, "web_preview", None)
    if web is not None:
        # The linked source URL/title — the highest-value field for tracing
        # which external article a channel post points at.
        info["webpage"] = {
            "url": getattr(web, "url", None),
            "display_url": getattr(web, "display_url", None),
            "title": getattr(web, "title", None),
            "description": getattr(web, "description", None),
            "site_name": getattr(web, "site_name", None),
        }

    return info


def format_message(message):
    """Flat, JSON-serialisable record for one message.

    Carries the curated columns extract_posts.py expects AND a complete `raw`
    dump of everything the Telegram API returned, so nothing is dropped."""
    sender_id = str(message.sender_id) if message.sender_id else None
    is_service = message.__class__.__name__ == "MessageService"

    fwd = getattr(message, "fwd_from", None)
    action = getattr(message, "action", None)

    row = {
        "id": message.id,
        "type": "service" if is_service else "message",
        "date": format_datetime(message.date),
        "date_unixtime": format_unixtime(message.date),
        "edited": format_datetime(message.edit_date),
        "edited_unixtime": format_unixtime(message.edit_date),
        "from": None,
        "from_id": sender_id,
        "author": getattr(message, "post_author", None),
        "grouped_id": getattr(message, "grouped_id", None),
        "via_bot_id": getattr(message, "via_bot_id", None),
        "pinned": bool(getattr(message, "pinned", False)),
        "silent": bool(getattr(message, "silent", False)),
        "post": bool(getattr(message, "post", False)),
        "noforwards": bool(getattr(message, "noforwards", False)),
        "ttl_period": getattr(message, "ttl_period", None),
        "restriction_reason": _json_safe(getattr(message, "restriction_reason", None)),
        "text": message.message or "",
        "text_entities": _json_safe(
            [entity.to_dict() for entity in (getattr(message, "entities", None) or [])]
        ),
        "reactions": format_reactions(message),
        # Telethon exposes channel post views via message.views. Telegram mostly
        # returns it for channel posts; for other messages it can be None/null.
        "views": getattr(message, "views", None),
        "forwards": getattr(message, "forwards", None),
        # Forward header: is this post itself a repost, and from where?
        "forwarded_from": getattr(fwd, "from_name", None) if fwd else None,
        "forwarded_from_id": peer_to_id(getattr(fwd, "from_id", None)) if fwd else None,
        "forwarded_from_post": getattr(fwd, "channel_post", None) if fwd else None,
        "forwarded_date": format_datetime(getattr(fwd, "date", None)) if fwd else None,
        "reply_to_message_id": get_reply_to_message_id(message),
        "reply_to_peer_id": get_reply_to_peer_id(message),
        "replies": get_replies_count(message),
        "inline_bot_buttons": extract_buttons(message),
        "action": action.__class__.__name__ if (is_service and action) else None,
        # Complete, loss-less copy of the raw API response for this message.
        "raw": raw_message_dict(message),
    }
    row.update(extract_media(message))
    return row


def normalize_message_date(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def write_channel_json(output_file: Path, output: dict):
    output_file.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


async def download_channel(client, channel: str, output_dir: Path, limit: int | None, wait_time: float | None):
    started_at = utc_now()
    entity = await client.get_entity(channel)
    channel_name = getattr(entity, "title", None) or getattr(entity, "username", channel)
    channel_id = getattr(entity, "id", None)
    channel_type = entity.__class__.__name__

    print(f"\nDownloading: {channel_name} ({channel})")

    messages = []
    async for message in client.iter_messages(
        entity,
        limit=limit,
        offset_date=DATE_TO,
        wait_time=wait_time,
    ):
        message_date = normalize_message_date(message.date)
        if message_date < DATE_FROM:
            break
        if message.message:
            messages.append(format_message(message))

    messages.reverse()

    output = {
        "id": channel_id,
        "name": channel_name,
        "type": channel_type,
        "messages": messages,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{safe_filename(channel)}.json"
    await asyncio.to_thread(write_channel_json, output_file, output)

    append_log(
        {
            "started_at": started_at,
            "finished_at": utc_now(),
            "status": "success",
            "channel": channel,
            "channel_id": channel_id,
            "channel_name": channel_name,
            "channel_type": channel_type,
            "messages_count": len(messages),
            "output_file": str(output_file),
        }
    )

    print(f"Saved {len(messages)} messages to {output_file}")


async def download_channel_with_log(client, channel: str, args, semaphore: asyncio.Semaphore):
    async with semaphore:
        started_at = utc_now()
        try:
            await download_channel(
                client,
                channel,
                args.output_dir,
                args.limit,
                args.iter_wait_time,
            )
        except Exception as exc:
            append_log(
                {
                    "started_at": started_at,
                    "finished_at": utc_now(),
                    "status": "failed",
                    "channel": channel,
                    "error": str(exc),
                }
            )
            print(f"Failed to download {channel}: {exc}")


async def check_connection(client):
    await client.connect()
    try:
        session = client.session
        print("Connected to Telegram API.")
        print("Session DC:", getattr(session, "dc_id", None))
        print("Session server:", getattr(session, "server_address", None))
        print("Session port:", getattr(session, "port", None))
        print("Authorized:", await client.is_user_authorized())
    finally:
        await client.disconnect()


async def main_async(args):
    api_id = int(get_required_env("TG_API_ID"))
    api_hash = get_required_env("TG_API_HASH")

    channels = load_channels(args.channels_file)
    client_kwargs = build_client_kwargs(args)
    client = TelegramClient(str(args.session_file), api_id, api_hash, **client_kwargs)

    if args.check_connection:
        await check_connection(client)
        return

    async with client:
        semaphore = asyncio.Semaphore(args.concurrency)
        tasks = [
            asyncio.create_task(download_channel_with_log(client, channel, args, semaphore))
            for channel in channels
        ]
        await asyncio.gather(*tasks)


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Download Telegram channel history to JSON files. "
            "Quick check: run with --limit 20, open the JSON, and inspect "
            "message fields views/forwards/replies/reply_to_message_id."
        )
    )
    parser.add_argument(
        "--channels-file",
        type=Path,
        default=DEFAULT_CHANNELS_FILE,
        help=f"Path to channels list. Default: {DEFAULT_CHANNELS_FILE}",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Directory for JSON files. Default: {DEFAULT_OUTPUT_DIR}",
    )
    parser.add_argument(
        "--session-file",
        type=Path,
        default=SESSION_FILE,
        help=f"Telethon session file without .session suffix. Default: {SESSION_FILE}",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Max messages per channel. By default downloads all available messages.",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=4,
        help=(
            "How many channels to download in parallel. Higher values can be faster, "
            "but may trigger Telegram flood limits. Default: 4."
        ),
    )
    parser.add_argument(
        "--iter-wait-time",
        type=float,
        default=None,
        help=(
            "Optional delay in seconds between Telethon history requests per channel. "
            "Default: Telethon decides automatically."
        ),
    )
    parser.add_argument(
        "--check-connection",
        action="store_true",
        help="Only connect to Telegram API, print session/DC info, and exit.",
    )
    parser.add_argument(
        "--connection",
        choices=sorted(CONNECTION_TYPES),
        default=None,
        help=(
            "Telethon transport. If direct MTProto times out, try "
            "tcp-obfuscated or http. Default: Telethon legacy default."
        ),
    )
    parser.add_argument(
        "--proxy",
        default=None,
        help=(
            "Optional proxy URL for Telegram API, e.g. socks5://127.0.0.1:1080 "
            "or http://127.0.0.1:8080. Can also be set via TG_PROXY."
        ),
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=None,
        help="Connection timeout in seconds. Default: Telethon legacy default.",
    )
    parser.add_argument(
        "--connection-retries",
        type=int,
        default=None,
        help="Telegram connection retries. Default: Telethon legacy default.",
    )
    parser.add_argument(
        "--retry-delay",
        type=int,
        default=None,
        help="Delay between connection retries in seconds. Default: Telethon legacy default.",
    )
    args = parser.parse_args()
    if args.concurrency < 1:
        parser.error("--concurrency must be >= 1")
    if args.iter_wait_time is not None and args.iter_wait_time < 0:
        parser.error("--iter-wait-time must be >= 0")
    return args


def main():
    args = parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
