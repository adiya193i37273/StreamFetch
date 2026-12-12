# StreamFetch — Free All-Quality YouTube Downloader

A lightweight local web app built with **Flask**, **yt-dlp**, and **FFmpeg** that lets you download YouTube videos in **any available quality** (144p, 240p, 360p, 480p, 720p HD, 1080p Full HD, 1440p 2K, 2160p 4K, 4320p 8K, 60fps) or extract **Audio Only** (MP3 320/192/128 kbps, M4A, OPUS).

## Features
- Fetches all available video resolutions and frame rates dynamically
- Merges high-resolution video + audio streams losslessly via FFmpeg
- Output container selection: **MP4**, **MKV**, or **WebM**
- Audio-only extraction: **MP3**, **M4A**, **OPUS**
- Live download progress bar (speed, ETA, size)
- Saved downloads history with direct browser save & delete

## Run Locally
```bash
cd /data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/scratch/yt-downloader
python3 app.py
```
Then open **http://127.0.0.1:5050** in your browser.
