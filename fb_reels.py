import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

GRAPH_API_VERSION = "v21.0"
DATA_DIR = Path(os.environ.get("STREAMFETCH_DATA_DIR") or Path(__file__).resolve().parent)
DATA_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_PATH = DATA_DIR / "fb_config.json"


def _load_store() -> Dict[str, Any]:
    """Load multi-profile Facebook config with backward-compatible migration."""
    if not CONFIG_PATH.exists():
        return {"profiles": [], "active_id": None}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if "profiles" in data and isinstance(data["profiles"], list):
            return {
                "profiles": data["profiles"],
                "active_id": data.get("active_id"),
            }
        # Migrate legacy single-page config
        if data.get("page_id") or data.get("page_token"):
            pid = uuid.uuid4().hex[:8]
            return {
                "profiles": [
                    {
                        "id": pid,
                        "name": "Default Page",
                        "page_id": str(data.get("page_id", "")),
                        "page_token": str(data.get("page_token", "")),
                    }
                ],
                "active_id": pid,
            }
    except Exception:
        pass
    return {"profiles": [], "active_id": None}


def _save_store(store: Dict[str, Any]) -> None:
    CONFIG_PATH.write_text(json.dumps(store, indent=2), encoding="utf-8")
    try:
        os.chmod(CONFIG_PATH, 0o600)
    except OSError:
        pass


def list_profiles() -> Dict[str, Any]:
    """Return all saved profiles with masked tokens."""
    store = _load_store()
    masked_list: List[Dict[str, Any]] = []
    for p in store["profiles"]:
        tok = p.get("page_token", "")
        masked = (tok[:6] + "..." + tok[-4:]) if len(tok) > 12 else ("*" * len(tok))
        masked_list.append(
            {
                "id": p["id"],
                "name": p.get("name") or p.get("page_id"),
                "page_id": p.get("page_id", ""),
                "has_token": bool(tok),
                "token_preview": masked,
            }
        )
    return {"profiles": masked_list, "active_id": store.get("active_id")}


def get_profile(profile_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Get a full profile (including token) by ID or active_id."""
    store = _load_store()
    target_id = profile_id or store.get("active_id")
    for p in store["profiles"]:
        if p["id"] == target_id:
            return p
    return store["profiles"][0] if store["profiles"] else None


def save_profile(name: str, page_id: str, page_token: str, profile_id: Optional[str] = None) -> Dict[str, Any]:
    """Create or update a named Facebook Page profile."""
    store = _load_store()
    name = name.strip() or f"Page {page_id[:6]}"
    page_id = page_id.strip()
    page_token = page_token.strip()

    if profile_id:
        for p in store["profiles"]:
            if p["id"] == profile_id:
                p["name"] = name
                p["page_id"] = page_id
                if page_token:
                    p["page_token"] = page_token
                store["active_id"] = profile_id
                _save_store(store)
                return p

    # Update by matching page_id if it already exists
    for p in store["profiles"]:
        if p.get("page_id") == page_id:
            p["name"] = name
            if page_token:
                p["page_token"] = page_token
            store["active_id"] = p["id"]
            _save_store(store)
            return p

    new_id = uuid.uuid4().hex[:8]
    entry = {
        "id": new_id,
        "name": name,
        "page_id": page_id,
        "page_token": page_token,
    }
    store["profiles"].append(entry)
    store["active_id"] = new_id
    _save_store(store)
    return entry


def delete_profile(profile_id: str) -> bool:
    store = _load_store()
    before = len(store["profiles"])
    store["profiles"] = [p for p in store["profiles"] if p["id"] != profile_id]
    if len(store["profiles"]) == before:
        return False
    if store.get("active_id") == profile_id:
        store["active_id"] = store["profiles"][0]["id"] if store["profiles"] else None
    _save_store(store)
    return True


def _post_form(url: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """Send an HTTP POST with form-urlencoded parameters and parse JSON."""
    encoded = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(url, data=encoded, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(body)
            msg = err_json.get("error", {}).get("message") or body
        except Exception:
            msg = body
        raise RuntimeError(f"Facebook API error ({exc.code}): {msg}") from exc


def upload_reel_to_facebook(
    video_path: str,
    caption: str,
    page_id: str,
    page_token: str,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """Upload and publish a local MP4 video as a Facebook Page Reel."""
    if not page_id or not page_token:
        raise ValueError("Facebook Page ID and Page Access Token are required.")
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")

    file_size = os.path.getsize(video_path)
    base_url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{page_id}/video_reels"

    if progress_cb:
        progress_cb("Initializing Facebook Reel upload...")
    start_res = _post_form(
        base_url,
        {
            "upload_phase": "start",
            "access_token": page_token,
        },
    )
    video_id = start_res.get("video_id")
    upload_url = start_res.get("upload_url")
    if not video_id or not upload_url:
        raise RuntimeError(f"Unexpected start response from Facebook: {start_res}")

    if progress_cb:
        progress_cb("Uploading video to Facebook...")
    with open(video_path, "rb") as f:
        video_bytes = f.read()

    upload_req = urllib.request.Request(
        upload_url,
        data=video_bytes,
        method="POST",
        headers={
            "Authorization": f"OAuth {page_token}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "application/octet-stream",
        },
    )
    try:
        with urllib.request.urlopen(upload_req, timeout=300) as resp:
            upload_res = json.loads(resp.read().decode("utf-8"))
            if not upload_res.get("success", True):
                raise RuntimeError(f"Facebook upload failed: {upload_res}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Facebook video upload error ({exc.code}): {body}") from exc

    if progress_cb:
        progress_cb("Publishing Facebook Reel...")
    finish_res = _post_form(
        base_url,
        {
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": caption,
            "access_token": page_token,
        },
    )

    return {
        "success": bool(finish_res.get("success", True)),
        "video_id": video_id,
        "reel_url": f"https://www.facebook.com/reel/{video_id}",
    }


def check_fb_token(page_id: str, page_token: str) -> Dict[str, Any]:
    """Inspect a token via Graph API /me and /me/permissions to diagnose issues."""
    if not page_token:
        return {"ok": False, "error": "No token provided."}

    def _get(path: str) -> Dict[str, Any]:
        sep = "&" if "?" in path else "?"
        url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{path}{sep}access_token={urllib.parse.quote(page_token)}"
        req = urllib.request.Request(url, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            return {"error": body}

    me = _get("me?fields=id,name")
    perms = _get("me/permissions")
    granted = [
        p.get("permission")
        for p in (perms.get("data") or [])
        if p.get("status") == "granted"
    ]
    token_id = str(me.get("id", ""))
    return {
        "ok": "error" not in me,
        "token_owner_id": token_id,
        "token_owner_name": me.get("name", ""),
        "matches_page_id": bool(page_id and token_id == str(page_id).strip()),
        "granted_permissions": granted,
        "raw_error": me.get("error"),
    }
