<p align="center">
  <img src="static/logo.png" alt="StreamFetch Logo" width="140" />
</p>

<h1 align="center">StreamFetch</h1>

<p align="center">
  <strong>Standalone Android APK &amp; Web App — Free All-Quality YouTube Downloader &amp; Facebook Reels Publisher</strong><br/>
  144p to 8K UHD • 60fps • MP3/M4A/OPUS • Multi-Page Facebook Reels • Zero-Setup Android APK
</p>

---

## Features

- **All YouTube Qualities (144p → 8K UHD)**: Dynamically fetches every available resolution and frame rate (30fps / 60fps) via `yt-dlp` and losslessly merges video + audio with `ffmpeg`.
- **Multiple Output Formats**: Download video as **MP4**, **MKV**, or **WebM**, or extract audio-only as **MP3** (320 / 192 / 128 kbps), **M4A**, or **OPUS**.
- **YouTube → Facebook Reels Publisher**:
  - Save **multiple named Facebook Page profiles** (Page Name, Page ID, Page Access Token) and switch between them.
  - Built-in **Verify Token** diagnostics to inspect token owner and granted permissions.
  - View & copy **Title** and **Description** separately, or quick-fill the Reel caption with **Title + Desc**, **Title Only**, or **Desc Only**.
- **Background Jobs & Persistence**: Downloads and Facebook Reel uploads continue in the background even if you close the browser tab; reopening restores active & recent jobs automatically (`jobs.json`).
- **Modern Mobile-First UI**: Dark-mode glassmorphic design with smooth animations, a sticky bottom navigation bar (**Download**, **FB Reels**, **Queue**, **Saved**), and installable **PWA** support.
- **Automated Android APK**: GitHub Actions automatically builds `StreamFetch.apk` and publishes it to **GitHub Releases**.

---

## Quick Start (Local / Termux / Linux)

### Prerequisites
- Python 3.10+
- `ffmpeg` installed and on `PATH`

### Install & Run
```bash
git clone https://github.com/adiya193i37273/StreamFetch.git
cd StreamFetch
pip install -r requirements.txt
python3 app.py
```
Open **http://127.0.0.1:5050** in your browser.

---

## Android APK
Download the latest `StreamFetch.apk` from [**GitHub Releases**](https://github.com/adiya193i37273/StreamFetch/releases/tag/latest).

> **Note**: The Android APK is a native WebView wrapper that connects to `http://127.0.0.1:5050` and uses Android's `DownloadManager` to save files to your phone's **Downloads** folder. Make sure the local server (`python3 app.py`) is running on your device when using the app.

---

## Facebook Reels Setup
1. Open **[Graph API Explorer](https://developers.facebook.com/tools/explorer/)** in your regular mobile/desktop browser.
2. Select your Meta App and add permissions: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `publish_video`.
3. Click **Generate Access Token** → **Edit settings** → select your Facebook Page(s).
4. Query `me/accounts` to get each Page's `id` and `access_token`.
5. Save them as named profiles inside StreamFetch's **FB Reels** tab.
