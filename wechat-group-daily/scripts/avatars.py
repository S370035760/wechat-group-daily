"""Read selected avatars from the local wx-cli profile for the report."""
import base64
from contextlib import closing
import io
import json
from pathlib import Path
import shutil
import sqlite3

PAGE_SIZE = 4096
BODY_END = PAGE_SIZE - 80
SQLITE_HEADER = b"SQLite format 3\0"
AVATAR_DB = "head_image/head_image.db"


def _find_config():
    wx = shutil.which("wx")
    candidates = [Path.cwd() / "config.json"]
    if wx:
        candidates.append(Path(wx).parent / "config.json")
    candidates.append(Path.home() / ".wx-cli" / "config.json")
    for path in candidates:
        try:
            data = _json(path)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get("db_dir"), str):
            return path, data
    raise FileNotFoundError("wx-cli configuration")


def _json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _open_cache(path, config_path, config):
    with path.open("rb") as handle:
        if handle.read(16) == SQLITE_HEADER:
            return sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    from Crypto.Cipher import AES

    key_file = config_path.parent / config.get("keys_file", "all_keys.json")
    entries = _json(key_file)
    entry = next((v for k, v in entries.items() if k.replace("\\", "/") == AVATAR_DB), None)
    key = bytes.fromhex(entry if isinstance(entry, str) else (entry or {}).get("enc_key", ""))
    if len(key) != 32:
        raise ValueError("No configured avatar cache key")

    encrypted = path.read_bytes()
    if not encrypted or len(encrypted) % PAGE_SIZE:
        raise ValueError("Incomplete avatar cache")
    raw = bytearray()
    for offset in range(0, len(encrypted), PAGE_SIZE):
        page = encrypted[offset:offset + PAGE_SIZE]
        cipher = AES.new(key, AES.MODE_CBC, page[BODY_END:BODY_END + 16])
        if offset == 0:
            raw.extend(SQLITE_HEADER)
        raw.extend(cipher.decrypt(page[16 if offset == 0 else 0:BODY_END]))
        raw.extend(bytes(PAGE_SIZE - BODY_END))

    # Open the last checkpointed snapshot in memory, independent of an active WAL.
    if raw[18:20] not in (b"\x02\x02", b"\x01\x01") or raw[16:18] != b"\x10\x00":
        raise ValueError("Unsupported avatar cache")
    raw[18:20] = b"\x01\x01"
    conn = sqlite3.connect(":memory:")
    try:
        conn.deserialize(bytes(raw))
    except Exception:
        conn.close()
        raise
    return conn


def visible_member_ids(groups):
    return {
        member_id
        for group in groups
        for member_id in (
            [member["id"] for member in group.get("leaderboard", [])]
            + [person["senderId"] for person in group.get("portraits", [])]
            + [src.get("senderId") for topic in group["topics"] for src in topic["sources"]]
        )
        if member_id
    }


def load_local_avatars(member_ids, config_path=None):
    """Return {account_id: image data URI}, plus a short status without private data."""
    if not member_ids:
        return {}, "no_members"
    try:
        from PIL import Image, ImageOps

        if config_path is None:
            config_path, config = _find_config()
        else:
            config = _json(config_path)
        db_path = Path(config["db_dir"]).expanduser() / AVATAR_DB
        avatars = {}
        with closing(_open_cache(db_path, config_path, config)) as db:
            for member_id in sorted(member_ids):
                row = db.execute(
                    "SELECT image_buffer FROM head_image WHERE username = ? "
                    "AND length(image_buffer) BETWEEN 1 AND 1048576 ORDER BY update_time DESC LIMIT 1",
                    (member_id,),
                ).fetchone()
                if not row:
                    continue
                try:
                    with Image.open(io.BytesIO(row[0])) as img:
                        if not (20 <= min(img.size) and max(img.size) <= 2048):
                            continue
                        thumb = ImageOps.fit(ImageOps.exif_transpose(img).convert("RGB"), (112, 112),
                                             method=Image.Resampling.LANCZOS)
                        output = io.BytesIO()
                        thumb.save(output, "PNG", optimize=True)
                except (OSError, ValueError, Image.DecompressionBombError):
                    continue
                avatars[member_id] = "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")
    except ImportError:
        return {}, "dependencies_missing"
    except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error):
        return {}, "cache_unavailable"
    return avatars, "complete" if len(avatars) == len(member_ids) else "partial"
