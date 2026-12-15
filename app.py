import json
import os
import re
import uuid
import time
import threading
import shutil
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import Flask, jsonify, render_template, request, send_file, abort
import yt_dlp

import fb_reels

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("STREAMFETCH_DATA_DIR") or BASE_DIR)
DATA_DIR.mkdir(parents=True, exist_ok=True)
DOWNLOAD_DIR = DATA_DIR / "downloads"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
JOBS_FILE = DATA_DIR / "jobs.json"

app = Flask(__name__)

# Job store protected by a lock and persisted to jobs.json
jobs_lock = threading.Lock()


def _load_jobs() -> Dict[str, Dict[str, Any]]:
    if not JOBS_FILE.exists():
        return {}
    try:
        data = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_jobs_locked() -> None:
    ordered = sorted(jobs.items(), key=lambda kv: kv[1].get("created_at", 0), reverse=True)[:30]
    try:
        JOBS_FILE.write_text(json.dumps(dict(ordered), indent=2), encoding="utf-8")
    except Exception:
        pass


jobs: Dict[str, Dict[str, Any]] = _load_jobs()


def format_bytes(num_bytes: Optional[float]) -> str:
    """Convert byte count to a human-readable string."""
    if not num_bytes or num_bytes <= 0:
        return "Unknown size"
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024.0:
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{size:.1f} PB"


def format_duration(seconds: Optional[int]) -> str:
    """Format seconds into HH:MM:SS or MM:SS."""
    if not seconds or seconds <= 0:
        return "0:00"
    seconds = int(seconds)
    hrs, rem = divmod(seconds, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def quality_badge(height: int) -> str:
    """Return a friendly resolution badge for a video height."""
    if height >= 4320:
        return "8K UHD"
    if height >= 2160:
        return "4K UHD"
    if height >= 1440:
        return "2K QHD"
    if height >= 1080:
        return "Full HD"
    if height >= 720:
        return "HD"
    return "SD"


def estimate_stream_size(fmt: Dict[str, Any], duration: Optional[int]) -> int:
    """Return exact or bitrate-estimated filesize in bytes."""
    size = fmt.get("filesize") or fmt.get("filesize_approx")
    if size:
        return int(size)
    tbr = fmt.get("tbr") or fmt.get("vbr") or fmt.get("abr")
    if tbr and duration:
        return int((float(tbr) * 1000 / 8) * float(duration))
    return 0


def build_quality_options(info: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    """Extract deduplicated video+audio and audio-only options from yt-dlp info."""
    formats = info.get("formats") or []
    duration = info.get("duration")

    # Find best audio stream size for accurate merged size estimation
    audio_streams = [
        f for f in formats
        if f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none")
    ]
    best_audio = max(
        audio_streams,
        key=lambda f: (f.get("abr") or 0, f.get("tbr") or 0),
        default=None,
    )
    best_audio_size = estimate_stream_size(best_audio, duration) if best_audio else 0

    # Group video streams by (height, fps_bucket) keeping the highest-quality codec/bitrate
    video_map: Dict[tuple, Dict[str, Any]] = {}
    for f in formats:
        vcodec = f.get("vcodec")
        height = f.get("height")
        if not vcodec or vcodec == "none" or not height:
            continue

        fps = int(round(f.get("fps") or 30))
        # Normalize common fps values into 30 or 60 buckets for clean UI grouping
        fps_label = fps if fps > 30 else 30
        key = (int(height), fps_label)

        v_size = estimate_stream_size(f, duration)
        has_audio = f.get("acodec") not in (None, "none")
        total_size = v_size if has_audio else (v_size + best_audio_size if v_size else 0)

        # Prefer mp4/h264/vp9/av1 with higher tbr
        ext = f.get("ext", "mp4")
        score = (
            1 if ext == "mp4" else 0,
            float(f.get("tbr") or 0),
            v_size,
        )

        existing = video_map.get(key)
        if not existing or score > existing["_score"]:
            video_map[key] = {
                "id": f"v_{height}_{fps_label}",
                "height": int(height),
                "fps": fps_label,
                "badge": quality_badge(int(height)),
                "label": f"{height}p",
                "fps_text": f"{fps_label}fps" if fps_label > 30 else "",
                "ext": "mp4",
                "vcodec": vcodec.split(".")[0],
                "filesize": total_size,
                "filesize_text": format_bytes(total_size) if total_size else "Est. varies",
                "format_selector": (
                    f"bestvideo[height={height}][fps>30]+bestaudio/bestvideo[height={height}]+bestaudio/best[height<={height}]"
                    if fps_label > 30
                    else f"bestvideo[height={height}][fps<=30]+bestaudio/bestvideo[height={height}]+bestaudio/best[height<={height}]"
                ),
                "_score": score,
            }

    video_options = sorted(
        video_map.values(),
        key=lambda x: (x["height"], x["fps"]),
        reverse=True,
    )
    for item in video_options:
        item.pop("_score", None)

    # Always include a "Best Available" option at the top if we have formats
    if video_options:
        top = video_options[0]
        video_options.insert(
            0,
            {
                "id": "v_best",
                "height": top["height"],
                "fps": top["fps"],
                "badge": "BEST",
                "label": f"Best ({top['height']}p)",
                "fps_text": top["fps_text"],
                "ext": "mp4",
                "vcodec": "auto",
                "filesize": top["filesize"],
                "filesize_text": top["filesize_text"],
                "format_selector": "bestvideo+bestaudio/best",
            },
        )

    audio_options = [
        {
            "id": "a_mp3_320",
            "label": "MP3 • 320 kbps",
            "badge": "HIGH",
            "ext": "mp3",
            "codec": "mp3",
            "bitrate": "320",
            "filesize_text": format_bytes(int((320 * 1000 / 8) * duration)) if duration else "Audio",
        },
        {
            "id": "a_mp3_192",
            "label": "MP3 • 192 kbps",
            "badge": "STD",
            "ext": "mp3",
            "codec": "mp3",
            "bitrate": "192",
            "filesize_text": format_bytes(int((192 * 1000 / 8) * duration)) if duration else "Audio",
        },
        {
            "id": "a_mp3_128",
            "label": "MP3 • 128 kbps",
            "badge": "LITE",
            "ext": "mp3",
            "codec": "mp3",
            "bitrate": "128",
            "filesize_text": format_bytes(int((128 * 1000 / 8) * duration)) if duration else "Audio",
        },
        {
            "id": "a_m4a",
            "label": "M4A / AAC • Best",
            "badge": "ORIG",
            "ext": "m4a",
            "codec": "m4a",
            "bitrate": "0",
            "filesize_text": format_bytes(best_audio_size) if best_audio_size else "Audio",
        },
        {
            "id": "a_opus",
            "label": "OPUS • Best",
            "badge": "ORIG",
            "ext": "opus",
            "codec": "opus",
            "bitrate": "0",
            "filesize_text": format_bytes(best_audio_size) if best_audio_size else "Audio",
        },
    ]

    return {"video": video_options, "audio": audio_options}


def sanitize_filename(name: str) -> str:
    """Remove unsafe path characters while keeping readable titles."""
    return re.sub(r'[\\/*?:"<>|]+', "_", name).strip()


def update_job(job_id: str, **kwargs: Any) -> None:
    """Thread-safe update of a download job."""
    with jobs_lock:
        if job_id in jobs:
            prev_status = jobs[job_id].get("status")
            jobs[job_id].update(kwargs)
            if kwargs.get("status") and kwargs.get("status") != prev_status:
                _save_jobs_locked()


def clean_video_file(filepath: str, remix: bool = False, watermark: str = "") -> str:
    """Strip all metadata from video (and optionally apply anti-reuse remix via ffmpeg)."""
    if shutil.which("ffmpeg") is None or not os.path.exists(filepath):
        return filepath

    base, ext = os.path.splitext(filepath)
    if ext.lower() not in (".mp4", ".mkv", ".webm", ".mov"):
        return filepath

    tmp_out = f"{base}.clean{ext}"
    if not remix:
        cmd = [
            "ffmpeg", "-y", "-i", filepath,
            "-map_metadata", "-1", "-map_chapters", "-1",
            "-c", "copy", tmp_out,
        ]
    else:
        vf_parts = [
            "scale=trunc(iw*1.04/2)*2:trunc(ih*1.04/2)*2",
            "crop=trunc(iw/1.04/2)*2:trunc(ih/1.04/2)*2",
            "setpts=PTS/1.02",
        ]
        if watermark.strip():
            safe_wm = watermark.strip().replace(":", "\\:").replace("'", "")
            vf_parts.append(
                f"drawtext=text='{safe_wm}':fontcolor=white@0.65:fontsize=28:x=(w-text_w)/2:y=h-80"
            )
        cmd = [
            "ffmpeg", "-y", "-i", filepath,
            "-map_metadata", "-1", "-map_chapters", "-1",
            "-vf", ",".join(vf_parts),
            "-af", "atempo=1.02",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            tmp_out,
        ]

    import subprocess
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    if res.returncode == 0 and os.path.exists(tmp_out) and os.path.getsize(tmp_out) > 0:
        os.replace(tmp_out, filepath)
    elif os.path.exists(tmp_out):
        os.remove(tmp_out)
    return filepath


def run_download_job(
    job_id: str,
    url: str,
    mode: str,
    format_selector: str,
    container: str,
    audio_codec: str,
    audio_bitrate: str,
    final_status: str = "completed",
    remix: bool = False,
    watermark: str = "",
) -> None:
    """Execute yt-dlp download in a background thread and track progress."""
    final_filepath: Optional[str] = None

    def progress_hook(d: Dict[str, Any]) -> None:
        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            percent = round((downloaded / total) * 100, 1) if total > 0 else 0.0
            speed = d.get("speed")
            eta = d.get("eta")
            update_job(
                job_id,
                status="downloading",
                percent=min(percent, 99.0),
                speed=f"{format_bytes(speed)}/s" if speed else "Calculating...",
                eta=format_duration(eta) if eta is not None else "--:--",
                downloaded=format_bytes(downloaded),
                total=format_bytes(total) if total else "Unknown",
            )
        elif status == "finished":
            nonlocal final_filepath
            final_filepath = d.get("filename")
            update_job(
                job_id,
                status="merging",
                percent=99.0,
                speed="Processing",
                eta="0:00",
            )

    def postprocessor_hook(d: Dict[str, Any]) -> None:
        nonlocal final_filepath
        if d.get("status") == "finished":
            info_dict = d.get("info_dict") or {}
            fp = info_dict.get("filepath") or info_dict.get("_filename")
            if fp and os.path.exists(fp):
                final_filepath = fp

    unique_prefix = job_id[:8]
    outtmpl = str(DOWNLOAD_DIR / f"%(title).120B [{unique_prefix}].%(ext)s")

    ydl_opts: Dict[str, Any] = {
        "outtmpl": outtmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "restrictfilenames": False,
        "windowsfilenames": True,
        "progress_hooks": [progress_hook],
        "postprocessor_hooks": [postprocessor_hook],
    }
    cookie_file = BASE_DIR / "cookies.txt"
    if cookie_file.is_file():
        ydl_opts["cookiefile"] = str(cookie_file)

    if mode == "audio":
        ydl_opts["format"] = "bestaudio/best"
        pp: Dict[str, Any] = {
            "key": "FFmpegExtractAudio",
            "preferredcodec": audio_codec,
        }
        if audio_bitrate and audio_bitrate != "0":
            pp["preferredquality"] = audio_bitrate
        ydl_opts["postprocessors"] = [pp]
    else:
        if shutil.which("ffmpeg") is None:
            ydl_opts["format"] = "best[ext=mp4]/best"
        else:
            ydl_opts["format"] = format_selector or "bestvideo+bestaudio/best"
            ydl_opts["merge_output_format"] = container if container in ("mp4", "mkv", "webm") else "mp4"

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not final_filepath or not os.path.exists(final_filepath):
                prepared = ydl.prepare_filename(info)
                # Check if merge_output_format or audio extension changed the final path
                base, _ = os.path.splitext(prepared)
                target_ext = audio_codec if mode == "audio" else ydl_opts.get("merge_output_format", "mp4")
                candidate = f"{base}.{target_ext}"
                if os.path.exists(candidate):
                    final_filepath = candidate
                elif os.path.exists(prepared):
                    final_filepath = prepared

        if not final_filepath or not os.path.exists(final_filepath):
            # Fallback search by unique_prefix in DOWNLOAD_DIR
            matches = list(DOWNLOAD_DIR.glob(f"*[{unique_prefix}]*"))
            if matches:
                final_filepath = str(matches[0])

        if final_filepath and os.path.exists(final_filepath):
            if mode == "video":
                update_job(job_id, status="merging", speed="Cleaning metadata..." if not remix else "Applying anti-reuse remix...")
                final_filepath = clean_video_file(final_filepath, remix=remix, watermark=watermark)
            filename = os.path.basename(final_filepath)
            size_bytes = os.path.getsize(final_filepath)
            update_job(
                job_id,
                status=final_status,
                percent=100.0 if final_status == "completed" else 99.0,
                speed="Done" if final_status == "completed" else "Uploading to Facebook...",
                eta="0:00" if final_status == "completed" else "--:--",
                filename=filename,
                filepath=final_filepath,
                filesize=format_bytes(size_bytes),
            )
        else:
            update_job(job_id, status="error", error="Download finished but output file was not found.")
    except Exception as exc:
        update_job(job_id, status="error", error=str(exc))


@app.route("/sw.js")
def service_worker():
    """Serve the PWA service worker from root scope."""
    resp = send_file(BASE_DIR / "static" / "sw.js", mimetype="application/javascript")
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@app.route("/")
def index():
    """Render the main web UI."""
    ffmpeg_ok = shutil.which("ffmpeg") is not None
    return render_template("index.html", ffmpeg_ok=ffmpeg_ok)


@app.route("/api/info", methods=["POST"])
def api_info():
    """Fetch video metadata and available download qualities."""
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not url:
        return jsonify({"error": "Please enter a valid YouTube URL."}), 400

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
    }
    # Optional exported Netscape cookies.txt for YouTube sessions that require sign-in.
    cookie_file = BASE_DIR / "cookies.txt"
    if cookie_file.is_file():
        ydl_opts["cookiefile"] = str(cookie_file)
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
        if not info:
            return jsonify({"error": "Could not extract video information."}), 400

        qualities = build_quality_options(info)
        return jsonify(
            {
                "id": info.get("id"),
                "title": info.get("title") or "Untitled Video",
                "thumbnail": info.get("thumbnail"),
                "channel": info.get("uploader") or info.get("channel") or "Unknown Channel",
                "duration": info.get("duration"),
                "duration_text": format_duration(info.get("duration")),
                "view_count": info.get("view_count"),
                "description": info.get("description") or "",
                "webpage_url": info.get("webpage_url") or url,
                "qualities": qualities,
                "advice": build_reel_advice(
                    info.get("title") or "",
                    info.get("duration"),
                    info.get("width"),
                    info.get("height"),
                ),
            }
        )
    except Exception as exc:
        # Fallback to YouTube oEmbed for title/thumbnail/advice if yt-dlp hits bot-check
        try:
            oembed_url = f"https://www.youtube.com/oembed?url={urllib.parse.quote(url)}&format=json"
            with urllib.request.urlopen(oembed_url, timeout=10) as resp:
                oe = json.loads(resp.read().decode("utf-8"))
            title = oe.get("title") or "YouTube Video"
            return jsonify(
                {
                    "id": None,
                    "title": title,
                    "thumbnail": oe.get("thumbnail_url"),
                    "channel": oe.get("author_name") or "YouTube",
                    "duration": None,
                    "duration_text": "Short",
                    "view_count": None,
                    "description": "",
                    "webpage_url": url,
                    "qualities": {"video": [], "audio": []},
                    "partial_warning": str(exc),
                    "advice": build_reel_advice(title, None, oe.get("width"), oe.get("height")),
                }
            )
        except Exception:
            return jsonify({"error": f"Failed to fetch video info: {exc}"}), 400


def build_reel_advice(title: str, duration: Any, width: Any, height: Any) -> Dict[str, Any]:
    """Generate Post/Skip verdict and 3 viral Reel captions based on Stupid Man & StupidmanAuto formulas."""
    t_lower = title.lower()
    is_vertical = bool(width and height and int(height) > int(width))
    dur = float(duration) if duration else None

    auto_kw = ("car", "bike", "supra", "gt", "bmw", "mustang", "thar", "scorpio", "splendor", "exhaust", "cold start", "drift", "engine", "turbo", "racing")
    is_auto = any(k in t_lower for k in auto_kw)

    reasons = []
    verdict = "POST IT ✅"
    if dur is not None:
        if dur <= 35:
            reasons.append(f"Great length ({int(dur)}s — sweet spot is 12–35s)")
        elif dur <= 55:
            reasons.append(f"Okay length ({int(dur)}s — try trimming under 35s if possible)")
        else:
            verdict = "TRIM OR SKIP ⚠️"
            reasons.append(f"Too long ({int(dur)}s — videos over 55s get lower completion)")

    if is_vertical:
        reasons.append("Vertical 9:16 format (ideal for Reels)")

    target_page = "StupidmanAuto" if is_auto else "Stupid Man"
    reasons.append(f"Best fit: {target_page}")

    clean_title = re.sub(r"#\S+", "", title).strip()
    if is_auto:
        captions = [
            f"{clean_title} 💀🔥 #cars #supercars #bikes #automotive #reels",
            f"Wait for it 😭🔊 #indianmemes #cars #bikes #reels #viral",
            f"This hits different 🔥🏁 #automotive #carsoftiktok #reels #trending",
        ]
    else:
        captions = [
            f"Wait for the end 😭🥀 #funny #memes #funnymoments #reels #foryou",
            f"{clean_title} 😭🤣 #memes #funny #reels #foryou",
            f"No way this actually happened 💀😭 #funnymoments #memes #viral #reels",
        ]

    return {
        "verdict": verdict,
        "target_page": target_page,
        "reasons": reasons,
        "captions": captions,
    }


@app.route("/api/download", methods=["POST"])
def api_download():
    """Start a background download job."""
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    mode = data.get("mode", "video")
    format_selector = data.get("format_selector", "bestvideo+bestaudio/best")
    container = data.get("container", "mp4")
    audio_codec = data.get("audio_codec", "mp3")
    audio_bitrate = str(data.get("audio_bitrate", "192"))
    title = data.get("title", "Video")
    remix = bool(data.get("remix", False))
    watermark = (data.get("watermark") or "").strip()

    if not url:
        return jsonify({"error": "Missing video URL."}), 400

    job_id = uuid.uuid4().hex
    with jobs_lock:
        jobs[job_id] = {
            "job_id": job_id,
            "title": title,
            "status": "queued",
            "percent": 0.0,
            "speed": "Starting...",
            "eta": "--:--",
            "downloaded": "0 B",
            "total": "Unknown",
            "filename": None,
            "filepath": None,
            "filesize": None,
            "error": None,
            "created_at": time.time(),
        }
        _save_jobs_locked()

    thread = threading.Thread(
        target=run_download_job,
        args=(job_id, url, mode, format_selector, container, audio_codec, audio_bitrate, "completed", remix, watermark),
        daemon=True,
    )
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/api/jobs", methods=["GET"])
def api_jobs():
    """Return active and recent jobs so closing/reopening the browser restores progress."""
    with jobs_lock:
        ordered = sorted(jobs.values(), key=lambda j: j.get("created_at", 0), reverse=True)[:20]
        payload = [{k: v for k, v in j.items() if k != "filepath"} for j in ordered]
    return jsonify({"jobs": payload})


@app.route("/api/status/<job_id>", methods=["GET"])
def api_status(job_id: str):
    """Return current progress for a download job."""
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            return jsonify({"error": "Job not found."}), 404
        payload = {k: v for k, v in job.items() if k != "filepath"}
    return jsonify(payload)


@app.route("/api/file/<job_id>", methods=["GET"])
def api_file(job_id: str):
    """Send the completed download file as an attachment."""
    with jobs_lock:
        job = jobs.get(job_id)
        if not job or job.get("status") != "completed":
            abort(404)
        filepath = job.get("filepath")
        filename = job.get("filename")

    if not filepath or not os.path.exists(filepath):
        abort(404)

    return send_file(filepath, as_attachment=True, download_name=filename)


@app.route("/api/history", methods=["GET"])
def api_history():
    """List downloaded files stored in DOWNLOAD_DIR."""
    files = []
    for entry in sorted(DOWNLOAD_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if entry.is_file() and not entry.name.startswith("."):
            stat = entry.stat()
            files.append(
                {
                    "filename": entry.name,
                    "size": format_bytes(stat.st_size),
                    "mtime": int(stat.st_mtime),
                }
            )
    return jsonify({"files": files})


@app.route("/api/history/file/<path:filename>", methods=["GET"])
def api_history_download(filename: str):
    """Download a file from the history list."""
    safe_path = (DOWNLOAD_DIR / filename).resolve()
    if safe_path.parent != DOWNLOAD_DIR.resolve() or not safe_path.is_file():
        abort(404)
    return send_file(safe_path, as_attachment=True, download_name=safe_path.name)


@app.route("/api/history/file/<path:filename>", methods=["DELETE"])
def api_history_delete(filename: str):
    """Delete a file from the history list."""
    safe_path = (DOWNLOAD_DIR / filename).resolve()
    if safe_path.parent != DOWNLOAD_DIR.resolve() or not safe_path.is_file():
        return jsonify({"error": "File not found."}), 404
    safe_path.unlink()
    return jsonify({"deleted": filename})


@app.route("/api/fb/profiles", methods=["GET", "POST"])
def api_fb_profiles():
    """List or save named Facebook Page profiles."""
    if request.method == "GET":
        return jsonify(fb_reels.list_profiles())

    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    page_id = (data.get("page_id") or "").strip()
    page_token = (data.get("page_token") or "").strip()
    profile_id = data.get("profile_id")

    if not page_id:
        return jsonify({"error": "Facebook Page ID is required."}), 400
    if not page_token and not profile_id:
        existing = fb_reels.get_profile(None)
        if not existing or existing.get("page_id") != page_id:
            return jsonify({"error": "Facebook Page Access Token is required."}), 400

    saved = fb_reels.save_profile(name, page_id, page_token, profile_id=profile_id)
    return jsonify({"saved": True, "profile_id": saved["id"], "name": saved["name"]})


@app.route("/api/fb/profiles/<profile_id>", methods=["DELETE"])
def api_fb_profile_delete(profile_id: str):
    """Delete a saved Facebook Page profile."""
    if not fb_reels.delete_profile(profile_id):
        return jsonify({"error": "Profile not found."}), 404
    return jsonify({"deleted": profile_id})


@app.route("/api/fb/check-token", methods=["POST"])
def api_fb_check_token():
    """Diagnose the selected or provided Facebook Page Access Token."""
    data = request.get_json(silent=True) or {}
    profile = fb_reels.get_profile(data.get("profile_id"))
    page_id = (data.get("page_id") or (profile or {}).get("page_id") or "").strip()
    page_token = (data.get("page_token") or (profile or {}).get("page_token") or "").strip()
    return jsonify(fb_reels.check_fb_token(page_id, page_token))


@app.route("/api/fb/analyze", methods=["POST"])
def api_fb_analyze():
    """Analyze a saved or provided Facebook Page."""
    data = request.get_json(silent=True) or {}
    profile = fb_reels.get_profile(data.get("profile_id"))
    page_id = (data.get("page_id") or (profile or {}).get("page_id") or "").strip()
    page_token = (data.get("page_token") or (profile or {}).get("page_token") or "").strip()
    return jsonify(fb_reels.analyze_fb_page(page_id, page_token))


def run_fb_reel_job(
    job_id: str,
    url: str,
    caption: str,
    page_id: str,
    page_token: str,
    format_selector: str = "",
    remix: bool = False,
    watermark: str = "",
) -> None:
    """Download YouTube video as MP4 and publish it to Facebook Reels."""
    if shutil.which("ffmpeg") is not None:
        fmt = format_selector or "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"
    else:
        fmt = "best[ext=mp4]/best"
    run_download_job(
        job_id=job_id,
        url=url,
        mode="video",
        format_selector=fmt,
        container="mp4",
        audio_codec="mp3",
        audio_bitrate="192",
        final_status="uploading_fb",
        remix=remix,
        watermark=watermark,
    )

    with jobs_lock:
        job = dict(jobs.get(job_id) or {})

    if job.get("status") != "uploading_fb" or not job.get("filepath"):
        return

    filepath = job["filepath"]
    try:
        update_job(
            job_id,
            status="uploading_fb",
            percent=99.0,
            speed="Uploading to Facebook...",
            eta="--:--",
        )
        res = fb_reels.upload_reel_to_facebook(
            video_path=filepath,
            caption=caption,
            page_id=page_id,
            page_token=page_token,
            progress_cb=lambda msg: update_job(job_id, speed=msg),
        )
        update_job(
            job_id,
            status="completed",
            percent=100.0,
            speed="Published to Facebook Reels",
            eta="0:00",
            reel_url=res.get("reel_url"),
        )
    except Exception as exc:
        update_job(job_id, status="error", error=str(exc))
    finally:
        if filepath and os.path.exists(filepath):
            try:
                os.remove(filepath)
            except OSError:
                pass


@app.route("/api/fb/post-reel", methods=["POST"])
def api_fb_post_reel():
    """Start a background job to download a YouTube video and post it as a Facebook Reel."""
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    caption = (data.get("caption") or "").strip()
    page_id = (data.get("page_id") or "").strip()
    page_token = (data.get("page_token") or "").strip()
    title = data.get("title") or "Facebook Reel"
    format_selector = (data.get("format_selector") or "").strip()
    remix = bool(data.get("remix", False))
    watermark = (data.get("watermark") or "").strip()

    profile = fb_reels.get_profile(data.get("profile_id"))
    if not page_id and profile:
        page_id = profile.get("page_id", "")
    if not page_token and profile:
        page_token = profile.get("page_token", "")

    if not url:
        return jsonify({"error": "Missing YouTube URL."}), 400
    if not page_id or not page_token:
        return jsonify({"error": "Please save or select a Facebook Page profile first."}), 400

    job_id = uuid.uuid4().hex
    with jobs_lock:
        jobs[job_id] = {
            "job_id": job_id,
            "title": f"FB Reel: {title}",
            "status": "queued",
            "percent": 0.0,
            "speed": "Starting...",
            "eta": "--:--",
            "downloaded": "0 B",
            "total": "Unknown",
            "filename": None,
            "filepath": None,
            "filesize": None,
            "reel_url": None,
            "error": None,
            "created_at": time.time(),
        }
        _save_jobs_locked()

    thread = threading.Thread(
        target=run_fb_reel_job,
        args=(job_id, url, caption, page_id, page_token, format_selector, remix, watermark),
        daemon=True,
    )
    thread.start()

    return jsonify({"job_id": job_id})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5050"))
    print(f"YouTube Downloader running at http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
