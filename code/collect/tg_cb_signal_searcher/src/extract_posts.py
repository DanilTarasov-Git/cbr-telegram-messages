"""Turn the freshly-parsed Telegram channel JSON into Parquet.

The downloader (`download_tg_channels.py`) now emits, per message, the curated
Telegram-Desktop-style flat fields AND a complete `raw` dump of everything the
Telegram API returned. This extractor preserves all of it across two files:

  * MAIN parquet  -> every flat / structured column (reactions, entities,
                     webpage, buttons, poll kept as JSON strings), no `raw`.
  * RAW  parquet  -> the loss-less `raw` dump per message, keyed by
                     (channel_id, message_id, source_file) so it joins back
                     onto the main table when a deep API field is needed.

Processing is streaming and per-channel: each channel's JSON is parsed one
message at a time, written to a part file, and the parts are then combined into
two single zstd-compressed parquets. This keeps memory bounded even for the
~700 MB channels and the ~950k-row total.
"""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


# --- Defaults point at the freshly re-parsed channels (new_with_views). ---
# repository copy: the original pointed at a folder on the co-author's machine; the default is now the current directory
DATA_ROOT = Path(".")
DEFAULT_RAW_DIR = DATA_ROOT / "data/raw/telegram_json/new_with_views"
DEFAULT_OUTPUT_DIR = DATA_ROOT / "data/clean"
DEFAULT_LOG_FILE = DATA_ROOT / "logs/extract_log.csv"

MAIN_PARQUET_NAME = "extracted_messages_full.parquet"
RAW_PARQUET_NAME = "extracted_messages_raw.parquet"
MAIN_PARTS_SUBDIR = "parts_full"
RAW_PARTS_SUBDIR = "parts_raw"

COMPRESSION = "zstd"

LOG_COLUMNS = [
    "started_at",
    "finished_at",
    "status",
    "source_file",
    "file_size_bytes",
    "channel_id",
    "channel_name",
    "channel_type",
    "messages_total",
    "rows_extracted",
    "error",
]


# --- Output schemas. Declaring them explicitly means every per-channel part
#     has identical types, so combining 100 parts never hits dtype drift. ---
MAIN_SCHEMA = pa.schema(
    [
        ("channel_id", pa.int64()),
        ("channel_name", pa.string()),
        ("channel_type", pa.string()),
        ("message_id", pa.int64()),
        ("message_type", pa.string()),
        ("post_date", pa.string()),
        ("post_date_unixtime", pa.string()),
        ("edited", pa.string()),
        ("edited_unixtime", pa.string()),
        ("from_name", pa.string()),
        ("from_id", pa.string()),
        ("actor", pa.string()),
        ("actor_id", pa.string()),
        ("action", pa.string()),
        ("title", pa.string()),
        ("author", pa.string()),
        ("grouped_id", pa.int64()),
        ("via_bot_id", pa.int64()),
        ("pinned", pa.bool_()),
        ("silent", pa.bool_()),
        ("post", pa.bool_()),
        ("noforwards", pa.bool_()),
        ("ttl_period", pa.int64()),
        ("restriction_reason", pa.string()),
        ("forwarded_from", pa.string()),
        ("forwarded_from_id", pa.string()),
        ("forwarded_from_post", pa.int64()),
        ("forwarded_date", pa.string()),
        ("reply_to_message_id", pa.int64()),
        ("reply_to_peer_id", pa.string()),
        ("replies", pa.int64()),
        ("text", pa.string()),
        ("text_entities", pa.string()),
        ("reactions_total", pa.int64()),
        ("has_reactions", pa.int8()),
        ("reactions", pa.string()),
        ("views", pa.int64()),
        ("forwards", pa.int64()),
        ("has_media", pa.int8()),
        ("media_class", pa.string()),
        ("media_type", pa.string()),
        ("mime_type", pa.string()),
        ("file_name", pa.string()),
        ("file_size", pa.int64()),
        ("photo", pa.string()),
        ("photo_file_size", pa.int64()),
        ("width", pa.int64()),
        ("height", pa.int64()),
        ("duration_seconds", pa.float64()),
        ("poll", pa.string()),
        ("inline_bot_buttons", pa.string()),
        ("webpage", pa.string()),
        ("webpage_url", pa.string()),
        ("source_file", pa.string()),
    ]
)

RAW_SCHEMA = pa.schema(
    [
        ("channel_id", pa.int64()),
        ("message_id", pa.int64()),
        ("source_file", pa.string()),
        ("raw", pa.string()),
    ]
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_log(log_file: Path, row: dict):
    log_file.parent.mkdir(parents=True, exist_ok=True)
    file_exists = log_file.exists()

    with log_file.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=LOG_COLUMNS)
        if not file_exists:
            writer.writeheader()
        writer.writerow({column: row.get(column, "") for column in LOG_COLUMNS})


# --------------------------------------------------------------------------- #
# Value coercion helpers
# --------------------------------------------------------------------------- #
def normalize_text(text_value) -> str:
    if text_value is None:
        return ""
    if isinstance(text_value, str):
        return text_value
    if isinstance(text_value, list):
        parts = []
        for item in text_value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                parts.append(normalize_text(item.get("text")))
        return "".join(parts)
    return str(text_value)


def to_int_or_none(value):
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return None


def to_float_or_none(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def to_str_or_none(value):
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return str(value)


def count_reactions(reactions) -> int:
    if isinstance(reactions, dict):
        reactions = reactions.get("results", [])
    if not isinstance(reactions, list):
        return 0
    total = 0
    for reaction in reactions:
        if isinstance(reaction, dict):
            total += to_int_or_none(reaction.get("count")) or 0
    return total


def json_or_empty(value) -> str:
    if value in (None, [], {}):
        return ""
    return json.dumps(value, ensure_ascii=False)


def compute_has_media(message: dict) -> int:
    # media_class is set by Telethon whenever message.media is not None;
    # the legacy keys are a belt-and-braces fallback.
    keys = ("media_class", "media_type", "mime_type", "file_name", "photo", "poll")
    return 1 if any(message.get(key) for key in keys) else 0


# --------------------------------------------------------------------------- #
# Streaming JSON parsing (one message at a time, memory-bounded)
# --------------------------------------------------------------------------- #
def extract_top_level_value(raw_text: str, key: str):
    """Read a scalar/array top-level value that appears before the messages
    array, without parsing the whole document."""
    decoder = json.JSONDecoder()
    marker = f'"{key}"'
    key_pos = raw_text.find(marker)
    messages_pos = raw_text.find('"messages"')

    if key_pos == -1 or (messages_pos != -1 and key_pos > messages_pos):
        return None

    colon_pos = raw_text.find(":", key_pos + len(marker))
    if colon_pos == -1:
        return None

    value_pos = colon_pos + 1
    while value_pos < len(raw_text) and raw_text[value_pos] in " \r\n\t":
        value_pos += 1

    try:
        value, _ = decoder.raw_decode(raw_text, value_pos)
    except json.JSONDecodeError:
        return None
    return value


def stream_messages(raw_text: str, error_sink: list):
    """Yield message objects one at a time, decoding incrementally so the full
    parsed document is never held in memory. Stops gracefully on truncated /
    malformed input, recording why in ``error_sink``."""
    decoder = json.JSONDecoder()
    marker_pos = raw_text.find('"messages"')
    if marker_pos == -1:
        error_sink.append("messages key not found")
        return

    array_start = raw_text.find("[", marker_pos)
    if array_start == -1:
        error_sink.append("messages array start not found")
        return

    index = array_start + 1
    total_length = len(raw_text)

    while index < total_length:
        while index < total_length and raw_text[index] in " \r\n\t,":
            index += 1

        if index >= total_length:
            error_sink.append("file ended before messages array was closed")
            return

        if raw_text[index] == "]":
            return  # clean end of array

        if raw_text[index] != "{":
            error_sink.append(f"unexpected character in messages array at offset {index}")
            return

        try:
            message, index = decoder.raw_decode(raw_text, index)
        except json.JSONDecodeError as exc:
            error_sink.append(f"stopped at malformed message near offset {index}: {exc}")
            return

        yield message


# --------------------------------------------------------------------------- #
# Row builders
# --------------------------------------------------------------------------- #
def build_main_row(message, channel_id, channel_name, channel_type, source_file):
    reactions = message.get("reactions")
    reactions_total = count_reactions(reactions)
    webpage = message.get("webpage")
    webpage_url = webpage.get("url") if isinstance(webpage, dict) else None

    return {
        "channel_id": to_int_or_none(channel_id),
        "channel_name": to_str_or_none(channel_name),
        "channel_type": to_str_or_none(channel_type),
        "message_id": to_int_or_none(message.get("id")),
        "message_type": to_str_or_none(message.get("type")),
        "post_date": to_str_or_none(message.get("date")),
        "post_date_unixtime": to_str_or_none(message.get("date_unixtime")),
        "edited": to_str_or_none(message.get("edited")),
        "edited_unixtime": to_str_or_none(message.get("edited_unixtime")),
        "from_name": to_str_or_none(message.get("from")),
        "from_id": to_str_or_none(message.get("from_id")),
        "actor": to_str_or_none(message.get("actor")),
        "actor_id": to_str_or_none(message.get("actor_id")),
        "action": to_str_or_none(message.get("action")),
        "title": to_str_or_none(message.get("title")),
        "author": to_str_or_none(message.get("author")),
        "grouped_id": to_int_or_none(message.get("grouped_id")),
        "via_bot_id": to_int_or_none(message.get("via_bot_id")),
        "pinned": bool(message.get("pinned", False)),
        "silent": bool(message.get("silent", False)),
        "post": bool(message.get("post", False)),
        "noforwards": bool(message.get("noforwards", False)),
        "ttl_period": to_int_or_none(message.get("ttl_period")),
        "restriction_reason": json_or_empty(message.get("restriction_reason")),
        "forwarded_from": to_str_or_none(message.get("forwarded_from")),
        "forwarded_from_id": to_str_or_none(message.get("forwarded_from_id")),
        "forwarded_from_post": to_int_or_none(message.get("forwarded_from_post")),
        "forwarded_date": to_str_or_none(message.get("forwarded_date")),
        "reply_to_message_id": to_int_or_none(message.get("reply_to_message_id")),
        "reply_to_peer_id": to_str_or_none(message.get("reply_to_peer_id")),
        "replies": to_int_or_none(message.get("replies")),
        "text": normalize_text(message.get("text")),
        "text_entities": json_or_empty(message.get("text_entities")),
        "reactions_total": reactions_total,
        "has_reactions": 1 if reactions_total > 0 else 0,
        "reactions": json_or_empty(reactions),
        "views": to_int_or_none(message.get("views")),
        "forwards": to_int_or_none(message.get("forwards")),
        "has_media": compute_has_media(message),
        "media_class": to_str_or_none(message.get("media_class")),
        "media_type": to_str_or_none(message.get("media_type")),
        "mime_type": to_str_or_none(message.get("mime_type")),
        "file_name": to_str_or_none(message.get("file_name")),
        "file_size": to_int_or_none(message.get("file_size")),
        "photo": to_str_or_none(message.get("photo")),
        "photo_file_size": to_int_or_none(message.get("photo_file_size")),
        "width": to_int_or_none(message.get("width")),
        "height": to_int_or_none(message.get("height")),
        "duration_seconds": to_float_or_none(message.get("duration_seconds")),
        "poll": json_or_empty(message.get("poll")),
        "inline_bot_buttons": json_or_empty(message.get("inline_bot_buttons")),
        "webpage": json_or_empty(webpage),
        "webpage_url": to_str_or_none(webpage_url),
        "source_file": source_file,
    }


def build_raw_row(message, channel_id, source_file):
    return {
        "channel_id": to_int_or_none(channel_id),
        "message_id": to_int_or_none(message.get("id")),
        "source_file": source_file,
        "raw": json_or_empty(message.get("raw")),
    }


def rows_to_table(rows: list, schema: pa.Schema) -> pa.Table:
    """Build a typed Arrow table directly from row dicts. Going through
    pa.array(..., type=) per column keeps Python ``None`` as a proper null and
    sidesteps pandas' NaN-coerces-ints-to-float problem."""
    arrays = [
        pa.array([row.get(field.name) for row in rows], type=field.type)
        for field in schema
    ]
    return pa.Table.from_arrays(arrays, schema=schema)


# --------------------------------------------------------------------------- #
# Per-channel processing
# --------------------------------------------------------------------------- #
def process_channel(file_path: Path):
    """Parse one channel JSON into (main_rows, raw_rows, channel_info)."""
    raw_text = file_path.read_text(encoding="utf-8")

    channel_id = extract_top_level_value(raw_text, "id")
    channel_name = extract_top_level_value(raw_text, "name") or file_path.stem
    channel_type = extract_top_level_value(raw_text, "type")
    source_file = file_path.name

    main_rows = []
    raw_rows = []
    skipped = 0
    error_sink = []

    for message in stream_messages(raw_text, error_sink):
        if not isinstance(message, dict):
            skipped += 1
            continue
        main_rows.append(
            build_main_row(message, channel_id, channel_name, channel_type, source_file)
        )
        raw_rows.append(build_raw_row(message, channel_id, source_file))

    if not main_rows:
        # Nothing recovered (e.g. empty/0-byte file): surface as a failure.
        reason = "; ".join(error_sink) or "no messages found"
        raise ValueError(f"no messages extracted: {reason}")

    status = "success"
    error = ""
    if error_sink:
        status = "partial_success"
        error = "; ".join(error_sink)
    if skipped:
        warning = f"skipped non-object messages: {skipped}"
        error = "; ".join(part for part in (error, warning) if part)

    channel_info = {
        "channel_id": channel_id,
        "channel_name": channel_name,
        "channel_type": channel_type,
        "messages_total": len(main_rows) + skipped,
        "status": status,
        "error": error,
    }
    return main_rows, raw_rows, channel_info


def write_part(rows: list, schema: pa.Schema, path: Path):
    table = rows_to_table(rows, schema)
    pq.write_table(table, path, compression=COMPRESSION)


def combine_parts(parts_dir: Path, out_path: Path, schema: pa.Schema) -> int:
    """Stream every part file into one parquet, one part in memory at a time."""
    part_files = sorted(parts_dir.glob("*.parquet"))
    if not part_files:
        return 0

    total = 0
    writer = pq.ParquetWriter(out_path, schema, compression=COMPRESSION)
    try:
        for part in part_files:
            table = pq.read_table(part)
            if table.schema != schema:
                table = table.cast(schema)
            writer.write_table(table)
            total += table.num_rows
    finally:
        writer.close()
    return total


# --------------------------------------------------------------------------- #
# Driver
# --------------------------------------------------------------------------- #
def select_files(raw_dir: Path, only: set | None, limit: int | None):
    json_files = sorted(raw_dir.glob("*.json"))
    if only:
        json_files = [f for f in json_files if f.stem in only]
    if limit is not None:
        json_files = json_files[:limit]
    return json_files


def main():
    args = parse_args()

    raw_dir = args.raw_dir
    out_dir = args.output_dir
    log_file = args.log_file
    main_parts_dir = out_dir / MAIN_PARTS_SUBDIR
    raw_parts_dir = out_dir / RAW_PARTS_SUBDIR

    out_dir.mkdir(parents=True, exist_ok=True)
    main_parts_dir.mkdir(parents=True, exist_ok=True)
    raw_parts_dir.mkdir(parents=True, exist_ok=True)

    only = set(s.strip() for s in args.only.split(",") if s.strip()) if args.only else None
    json_files = select_files(raw_dir, only, args.limit)

    if not json_files:
        print(f"No JSON files found in {raw_dir}.")
        return

    print(f"Input dir : {raw_dir}")
    print(f"Output dir: {out_dir}")
    print(f"Channels  : {len(json_files)}")

    total_rows = 0
    failed_files = []
    partial_files = []

    for file_path in json_files:
        started_at = utc_now()
        main_part = main_parts_dir / f"{file_path.stem}.parquet"
        raw_part = raw_parts_dir / f"{file_path.stem}.parquet"

        if args.resume and main_part.exists() and raw_part.exists():
            print(f"skip (resume): {file_path.name}")
            continue

        print(f"\nProcessing: {file_path.name}")
        try:
            main_rows, raw_rows, channel_info = process_channel(file_path)
            write_part(main_rows, MAIN_SCHEMA, main_part)
            write_part(raw_rows, RAW_SCHEMA, raw_part)
            total_rows += len(main_rows)

            append_log(
                log_file,
                {
                    "started_at": started_at,
                    "finished_at": utc_now(),
                    "status": channel_info["status"],
                    "source_file": file_path.name,
                    "file_size_bytes": file_path.stat().st_size,
                    "channel_id": channel_info["channel_id"],
                    "channel_name": channel_info["channel_name"],
                    "channel_type": channel_info["channel_type"],
                    "messages_total": channel_info["messages_total"],
                    "rows_extracted": len(main_rows),
                    "error": channel_info["error"],
                },
            )

            print(f"  {channel_info['status']}: rows={len(main_rows)}")
            if channel_info["status"] == "partial_success":
                partial_files.append(file_path.name)

        except Exception as exc:
            append_log(
                log_file,
                {
                    "started_at": started_at,
                    "finished_at": utc_now(),
                    "status": "failed",
                    "source_file": file_path.name,
                    "file_size_bytes": file_path.stat().st_size,
                    "error": str(exc),
                },
            )
            print(f"  ERROR: {exc}")
            failed_files.append(file_path.name)
            continue

    if args.no_combine:
        print("\n--no-combine set: skipping combine step.")
    else:
        print("\nCombining parts into single parquets...")
        main_out = out_dir / MAIN_PARQUET_NAME
        raw_out = out_dir / RAW_PARQUET_NAME
        main_count = combine_parts(main_parts_dir, main_out, MAIN_SCHEMA)
        raw_count = combine_parts(raw_parts_dir, raw_out, RAW_SCHEMA)
        print(f"  {main_out}  ({main_count:,} rows)")
        print(f"  {raw_out}  ({raw_count:,} rows)")

    print(f"\nTotal rows extracted this run: {total_rows:,}")
    print(f"Parse log: {log_file}")
    if partial_files:
        print("\nPartially recovered files:")
        for name in partial_files:
            print(f" - {name}")
    if failed_files:
        print("\nProblem files (skipped):")
        for name in failed_files:
            print(f" - {name}")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Extract Telegram channel JSON (new_with_views schema) into "
        "a main parquet + a loss-less raw sidecar parquet."
    )
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR,
                        help=f"Directory of channel JSON files. Default: {DEFAULT_RAW_DIR}")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR,
                        help=f"Output directory. Default: {DEFAULT_OUTPUT_DIR}")
    parser.add_argument("--log-file", type=Path, default=DEFAULT_LOG_FILE,
                        help=f"CSV parse log. Default: {DEFAULT_LOG_FILE}")
    parser.add_argument("--only", default=None,
                        help="Comma-separated channel file stems to process (smoke test).")
    parser.add_argument("--limit", type=int, default=None,
                        help="Process only the first N JSON files.")
    parser.add_argument("--resume", action="store_true",
                        help="Skip channels whose part files already exist.")
    parser.add_argument("--no-combine", action="store_true",
                        help="Write per-channel parts only; skip the combine step.")
    return parser.parse_args()


if __name__ == "__main__":
    main()
