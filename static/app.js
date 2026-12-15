const urlInput = document.getElementById("url-input");
const pasteBtn = document.getElementById("paste-btn");
const fetchForm = document.getElementById("fetch-form");
const fetchBtn = document.getElementById("fetch-btn");
const fetchSpinner = document.getElementById("fetch-spinner");

const videoSection = document.getElementById("video-section");
const videoThumb = document.getElementById("video-thumb");
const videoDuration = document.getElementById("video-duration");
const videoTitle = document.getElementById("video-title");
const videoChannel = document.getElementById("video-channel");
const videoViews = document.getElementById("video-views");
const containerRow = document.getElementById("container-row");
const containerSelect = document.getElementById("container-select");

const videoQualitiesEl = document.getElementById("video-qualities");
const audioQualitiesEl = document.getElementById("audio-qualities");
const fbReelPanel = document.getElementById("fb-reel-panel");
const fbProfileSelect = document.getElementById("fb-profile-select");
const fbDelProfileBtn = document.getElementById("fb-del-profile-btn");
const fbPageNameInput = document.getElementById("fb-page-name");
const fbPageIdInput = document.getElementById("fb-page-id");
const fbPageTokenInput = document.getElementById("fb-page-token");
const fbSaveBtn = document.getElementById("fb-save-btn");
const fbCheckBtn = document.getElementById("fb-check-btn");
const fbAnalyzeBtn = document.getElementById("fb-analyze-btn");
const fbAnalyticsBox = document.getElementById("fb-analytics-box");
const fbCheckResult = document.getElementById("fb-check-result");
const fbConfigStatus = document.getElementById("fb-config-status");
const ytTitleBox = document.getElementById("yt-title-box");
const ytDescBox = document.getElementById("yt-desc-box");
const copyTitleBtn = document.getElementById("copy-title-btn");
const copyDescBtn = document.getElementById("copy-desc-btn");
const capBothBtn = document.getElementById("cap-both-btn");
const capTitleBtn = document.getElementById("cap-title-btn");
const capDescBtn = document.getElementById("cap-desc-btn");
const fbCaptionInput = document.getElementById("fb-caption");
const fbPostBtn = document.getElementById("fb-post-btn");
const fbPostAllBtn = document.getElementById("fb-post-all-btn");
const fbQualitySelect = document.getElementById("fb-quality-select");
const antiReuseToggle = document.getElementById("anti-reuse-toggle");
const watermarkInput = document.getElementById("watermark-input");
const capCharCount = document.getElementById("cap-char-count");
const saveThumbBtn = document.getElementById("save-thumb-btn");
const fetchSkeleton = document.getElementById("fetch-skeleton");
const advisorBox = document.getElementById("advisor-box");
const advisorVerdict = document.getElementById("advisor-verdict");
const advisorPage = document.getElementById("advisor-page");
const advisorReasons = document.getElementById("advisor-reasons");
const advisorCaptions = document.getElementById("advisor-captions");
const historySearch = document.getElementById("history-search");
const splashScreen = document.getElementById("splash-screen");
const tabBtns = document.querySelectorAll(".tab-btn");

const jobsSection = document.getElementById("jobs-section");
const jobsList = document.getElementById("jobs-list");
const historyList = document.getElementById("history-list");
const refreshHistoryBtn = document.getElementById("refresh-history-btn");
const toastContainer = document.getElementById("toast-container");

let currentVideo = null;
const activePolls = new Map();

function showToast(message, type = "info") {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  toastContainer.appendChild(el);
  setTimeout(() => el.remove(), 3800);
}

function formatViews(count) {
  if (!count) return "YouTube";
  if (count >= 1_000_000) return `${(count / 1_000_000).toFixed(1)}M views`;
  if (count >= 1_000) return `${(count / 1_000).toFixed(1)}K views`;
  return `${count} views`;
}

pasteBtn.addEventListener("click", async () => {
  try {
    const text = await navigator.clipboard.readText();
    if (text) {
      urlInput.value = text.trim();
      showToast("URL pasted from clipboard", "ok");
    }
  } catch {
    showToast("Clipboard access blocked — paste manually", "info");
  }
});

tabBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    tabBtns.forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const tab = btn.dataset.tab;
    if (tab === "video") {
      videoQualitiesEl.classList.remove("hidden");
      audioQualitiesEl.classList.add("hidden");
      fbReelPanel.classList.add("hidden");
      containerRow.classList.remove("hidden");
    } else if (tab === "audio") {
      videoQualitiesEl.classList.add("hidden");
      audioQualitiesEl.classList.remove("hidden");
      fbReelPanel.classList.add("hidden");
      containerRow.classList.add("hidden");
    } else {
      videoQualitiesEl.classList.add("hidden");
      audioQualitiesEl.classList.add("hidden");
      fbReelPanel.classList.remove("hidden");
      containerRow.classList.add("hidden");
    }
  });
});

fetchForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = urlInput.value.trim();
  if (!url) return;

  fetchBtn.disabled = true;
  fetchSpinner.classList.remove("hidden");
  videoSection.classList.add("hidden");
  if (fetchSkeleton) fetchSkeleton.classList.remove("hidden");

  try {
    const res = await fetch("/api/info", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.error || "Failed to fetch video info");
    }
    currentVideo = data;
    renderVideoInfo(data);
  } catch (err) {
    showToast(err.message);
  } finally {
    fetchBtn.disabled = false;
    fetchSpinner.classList.add("hidden");
    if (fetchSkeleton) fetchSkeleton.classList.add("hidden");
  }
});

function renderVideoInfo(data) {
  videoThumb.src = data.thumbnail || "";
  if (saveThumbBtn && data.thumbnail) {
    saveThumbBtn.href = data.thumbnail;
  }
  videoDuration.textContent = data.duration_text || "0:00";
  videoTitle.textContent = data.title || "Untitled";
  videoChannel.textContent = data.channel || "Unknown";
  videoViews.textContent = formatViews(data.view_count);

  const desc = (data.description || "").trim();
  ytTitleBox.value = data.title || "";
  ytDescBox.value = desc;
  fbCaptionInput.value = desc ? `${data.title}\n\n${desc}` : (data.title || "");
  updateCapCount();

  if (advisorBox && data.advice) {
    advisorBox.classList.remove("hidden");
    advisorVerdict.textContent = data.advice.verdict || "POST IT ✅";
    advisorPage.textContent = `Best for: ${data.advice.target_page || "Stupid Man"}`;
    advisorReasons.textContent = (data.advice.reasons || []).join(" • ");
    advisorCaptions.innerHTML = "";
    (data.advice.captions || []).forEach((cap) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "ghost-btn small";
      btn.style.textAlign = "left";
      btn.textContent = `Use: ${cap}`;
      btn.addEventListener("click", () => {
        fbCaptionInput.value = cap;
        updateCapCount();
        showToast("Caption applied!", "ok");
      });
      advisorCaptions.appendChild(btn);
    });
  }

  if (fbQualitySelect) {
    fbQualitySelect.innerHTML = "";
    const videos = data.qualities?.video || [];
    if (videos.length === 0) {
      fbQualitySelect.innerHTML = `<option value="best[ext=mp4]/best">Best Available (Auto)</option>`;
    } else {
      videos.forEach((q) => {
        const opt = document.createElement("option");
        opt.value = q.format_selector;
        opt.textContent = `${q.label}${q.fps_text ? " " + q.fps_text : ""} (${q.filesize_text})`;
        fbQualitySelect.appendChild(opt);
      });
    }
  }

  videoQualitiesEl.innerHTML = "";
  audioQualitiesEl.innerHTML = "";

  const videos = data.qualities?.video || [];
  if (videos.length === 0) {
    videoQualitiesEl.innerHTML = `<p class="empty-msg">No video streams found.</p>`;
  } else {
    videos.forEach((q) => {
      const card = document.createElement("div");
      card.className = "quality-item";
      const isUhd = q.height >= 1440 || q.badge === "BEST";
      card.innerHTML = `
        <div class="q-top">
          <span class="q-res">${q.label} ${q.fps_text ? `<small>${q.fps_text}</small>` : ""}</span>
          <span class="q-badge ${isUhd ? "uhd" : ""}">${q.badge}</span>
        </div>
        <div class="q-meta">
          <span>${q.vcodec || "video"}</span>
          <span>${q.filesize_text}</span>
        </div>
        <button type="button" class="q-dl-btn">Download</button>
      `;
      card.querySelector(".q-dl-btn").addEventListener("click", () => {
        startDownload({
          url: data.webpage_url,
          title: `${data.title} (${q.label})`,
          mode: "video",
          format_selector: q.format_selector,
          container: containerSelect.value,
          remix: antiReuseToggle ? antiReuseToggle.checked : false,
          watermark: watermarkInput ? watermarkInput.value.trim() : "",
        });
      });
      videoQualitiesEl.appendChild(card);
    });
  }

  const audios = data.qualities?.audio || [];
  audios.forEach((a) => {
    const card = document.createElement("div");
    card.className = "quality-item";
    card.innerHTML = `
      <div class="q-top">
        <span class="q-res">${a.label}</span>
        <span class="q-badge">${a.badge}</span>
      </div>
      <div class="q-meta">
        <span>${a.ext.toUpperCase()}</span>
        <span>${a.filesize_text}</span>
      </div>
      <button type="button" class="q-dl-btn">Download Audio</button>
    `;
    card.querySelector(".q-dl-btn").addEventListener("click", () => {
      startDownload({
        url: data.webpage_url,
        title: `${data.title} (${a.label})`,
        mode: "audio",
        audio_codec: a.codec,
        audio_bitrate: a.bitrate,
      });
    });
    audioQualitiesEl.appendChild(card);
  });

  videoSection.classList.remove("hidden");
}

async function startDownload(payload) {
  try {
    const res = await fetch("/api/download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Could not start download");

    jobsSection.classList.remove("hidden");
    createJobRow(data.job_id, payload.title);
    pollJob(data.job_id);
    showToast("Download started!", "ok");
  } catch (err) {
    showToast(err.message);
  }
}

function createJobRow(jobId, title) {
  const row = document.createElement("div");
  row.className = "job-row";
  row.id = `job-${jobId}`;
  row.innerHTML = `
    <div class="job-head">
      <span class="job-title"></span>
      <span class="job-pct">0%</span>
    </div>
    <div class="progress-track">
      <div class="progress-fill"></div>
    </div>
    <div class="job-foot">
      <span class="job-stats">Queued...</span>
      <span class="job-action"></span>
    </div>
  `;
  row.querySelector(".job-title").textContent = title;
  jobsList.prepend(row);
}

function pollJob(jobId) {
  const timer = setInterval(async () => {
    try {
      const res = await fetch(`/api/status/${jobId}`);
      if (!res.ok) return;
      const job = await res.json();
      const row = document.getElementById(`job-${jobId}`);
      if (!row) {
        clearInterval(timer);
        return;
      }

      const pct = job.percent ?? 0;
      row.querySelector(".job-pct").textContent = `${pct}%`;
      row.querySelector(".progress-fill").style.width = `${pct}%`;

      if (job.status === "downloading") {
        row.querySelector(".job-stats").textContent =
          `Downloading • ${job.downloaded} / ${job.total} • ${job.speed} • ETA ${job.eta}`;
      } else if (job.status === "merging") {
        row.querySelector(".job-stats").textContent = "Merging video & audio with FFmpeg...";
      } else if (job.status === "uploading_fb") {
        row.querySelector(".job-stats").textContent = job.speed || "Uploading to Facebook Reels...";
      } else if (job.status === "completed") {
        clearInterval(timer);
        activePolls.delete(jobId);
        if (job.reel_url) {
          row.querySelector(".job-stats").textContent = "Published to Facebook Reels!";
          row.querySelector(".job-action").innerHTML =
            `<a class="ghost-btn small" href="${job.reel_url}" target="_blank" rel="noopener">View Reel</a>`;
          showToast("Published to Facebook Reels!", "ok");
          loadHistory();
          return;
        }
        row.querySelector(".job-stats").textContent = `Ready (${job.filesize})`;
        row.querySelector(".job-action").innerHTML =
          `<a class="ghost-btn small" href="/api/file/${jobId}">Save File</a>`;
        showToast("Download complete!", "ok");
        loadHistory();

        // Trigger browser download automatically
        const a = document.createElement("a");
        a.href = `/api/file/${jobId}`;
        a.download = job.filename || "";
        document.body.appendChild(a);
        a.click();
        a.remove();
      } else if (job.status === "error") {
        clearInterval(timer);
        activePolls.delete(jobId);
        row.querySelector(".job-stats").textContent = `Error: ${job.error}`;
        showToast(`Download failed: ${job.error}`);
      }
    } catch {
      // Ignore transient poll errors
    }
  }, 900);
  activePolls.set(jobId, timer);
}

let cachedHistoryFiles = [];

function renderHistoryList() {
  const q = (historySearch?.value || "").trim().toLowerCase();
  const files = q
    ? cachedHistoryFiles.filter((f) => f.filename.toLowerCase().includes(q))
    : cachedHistoryFiles;
  if (files.length === 0) {
    historyList.innerHTML = `<p class="empty-msg">${q ? "No matching files." : "No downloaded files yet."}</p>`;
    return;
  }
  historyList.innerHTML = "";
  files.forEach((f) => {
    const row = document.createElement("div");
    row.className = "history-row";
    row.innerHTML = `
      <div class="history-info">
        <div class="history-name"></div>
        <div class="history-size"></div>
      </div>
      <div class="history-actions">
        <a class="ghost-btn small" href="/api/history/file/${encodeURIComponent(f.filename)}">Save</a>
        <button type="button" class="ghost-btn small danger">Delete</button>
      </div>
    `;
    row.querySelector(".history-name").textContent = f.filename;
    row.querySelector(".history-size").textContent = f.size;
    row.querySelector(".danger").addEventListener("click", async () => {
      await fetch(`/api/history/file/${encodeURIComponent(f.filename)}`, {
        method: "DELETE",
      });
      showToast("File deleted", "info");
      loadHistory();
    });
    historyList.appendChild(row);
  });
}

if (historySearch) {
  historySearch.addEventListener("input", renderHistoryList);
}

async function loadHistory() {
  try {
    const res = await fetch("/api/history");
    const data = await res.json();
    cachedHistoryFiles = data.files || [];
    renderHistoryList();
  } catch {
    historyList.innerHTML = `<p class="empty-msg">Could not load history.</p>`;
  }
}

refreshHistoryBtn.addEventListener("click", loadHistory);
loadHistory();

let fbProfiles = [];

async function loadFbProfiles() {
  try {
    const res = await fetch("/api/fb/profiles");
    const data = await res.json();
    fbProfiles = data.profiles || [];
    fbProfileSelect.innerHTML = `<option value="">-- Add New Facebook Page --</option>`;
    fbProfiles.forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p.id;
      opt.textContent = `${p.name} (${p.page_id})`;
      fbProfileSelect.appendChild(opt);
    });
    if (data.active_id && fbProfiles.some((p) => p.id === data.active_id)) {
      fbProfileSelect.value = data.active_id;
    }
    syncSelectedProfile();
  } catch {
    // ignore
  }
}

function syncSelectedProfile() {
  const id = fbProfileSelect.value;
  const prof = fbProfiles.find((p) => p.id === id);
  if (prof) {
    fbPageNameInput.value = prof.name || "";
    fbPageIdInput.value = prof.page_id || "";
    fbPageTokenInput.value = "";
    fbConfigStatus.textContent = prof.has_token ? `Saved (${prof.token_preview})` : "No token";
    fbConfigStatus.classList.toggle("ready", prof.has_token);
  } else {
    fbPageNameInput.value = "";
    fbPageIdInput.value = "";
    fbPageTokenInput.value = "";
    fbConfigStatus.textContent = "New profile";
    fbConfigStatus.classList.remove("ready");
  }
}

fbProfileSelect.addEventListener("change", syncSelectedProfile);

fbDelProfileBtn.addEventListener("click", async () => {
  const id = fbProfileSelect.value;
  if (!id) return;
  await fetch(`/api/fb/profiles/${encodeURIComponent(id)}`, { method: "DELETE" });
  showToast("Page profile deleted", "info");
  loadFbProfiles();
});

fbSaveBtn.addEventListener("click", async () => {
  const profile_id = fbProfileSelect.value || null;
  const name = fbPageNameInput.value.trim();
  const page_id = fbPageIdInput.value.trim();
  const page_token = fbPageTokenInput.value.trim();
  try {
    const res = await fetch("/api/fb/profiles", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ profile_id, name, page_id, page_token }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to save profile");
    fbPageTokenInput.value = "";
    showToast(`Saved "${data.name}"!`, "ok");
    loadFbProfiles();
  } catch (err) {
    showToast(err.message);
  }
});

fbCheckBtn.addEventListener("click", async () => {
  fbCheckResult.textContent = "Checking token...";
  try {
    const res = await fetch("/api/fb/check-token", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        profile_id: fbProfileSelect.value || null,
        page_id: fbPageIdInput.value.trim(),
        page_token: fbPageTokenInput.value.trim(),
      }),
    });
    const d = await res.json();
    if (!d.ok) {
      fbCheckResult.textContent = `Token error: ${d.error || d.raw_error || "Invalid token"}`;
      fbCheckResult.classList.remove("ready");
      return;
    }
    const matchText = d.matches_page_id
      ? "Matches Page ID"
      : `Token belongs to "${d.token_owner_name}" (${d.token_owner_id}), NOT your Page ID!`;
    const perms = (d.granted_permissions || []).join(", ") || "none";
    fbCheckResult.textContent = `${matchText} | Permissions: ${perms}`;
    fbCheckResult.classList.toggle("ready", d.matches_page_id);
  } catch (err) {
    fbCheckResult.textContent = `Check failed: ${err.message}`;
  }
});

if (fbAnalyzeBtn) {
  fbAnalyzeBtn.addEventListener("click", async () => {
    fbAnalyticsBox.classList.remove("hidden");
    fbAnalyticsBox.innerHTML = `<p class="muted-text">Analyzing Facebook Page...</p>`;
    try {
      const res = await fetch("/api/fb/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          profile_id: fbProfileSelect.value || null,
          page_id: fbPageIdInput.value.trim(),
          page_token: fbPageTokenInput.value.trim(),
        }),
      });
      const d = await res.json();
      if (!d.ok) {
        fbAnalyticsBox.innerHTML = `<p class="empty-msg">Error: ${d.error || "Could not analyze page"}</p>`;
        return;
      }
      const p = d.page;
      const s = d.summary;
      const vidsHtml = (d.videos || []).slice(0, 5).map((v) =>
        `<div style="padding:6px 0;border-top:1px solid var(--border);font-size:0.8rem;">
          <div><strong>${v.caption}</strong></div>
          <div style="color:var(--muted);">${v.created_time} • 👁 ${v.views} • 👍 ${v.likes} • 💬 ${v.comments}</div>
        </div>`
      ).join("");
      fbAnalyticsBox.innerHTML = `
        <div style="margin-top:8px;padding:10px;background:var(--bg);border-radius:10px;border:1px solid var(--border);">
          <div style="font-weight:700;font-size:0.95rem;">${p.name} <small style="color:var(--muted);">(${p.category})</small></div>
          <div style="font-size:0.82rem;color:var(--muted);margin:4px 0 8px;">
            Followers: <strong>${p.followers}</strong> • Recent Videos: <strong>${s.recent_count}</strong> • Total Views: <strong>${s.total_views}</strong> • Avg Views: <strong>${s.avg_views}</strong>
          </div>
          ${vidsHtml || '<div style="font-size:0.8rem;color:var(--muted);">No recent videos found.</div>'}
        </div>
      `;
    } catch (err) {
      fbAnalyticsBox.innerHTML = `<p class="empty-msg">Analyze failed: ${err.message}</p>`;
    }
  });
}

copyTitleBtn.addEventListener("click", async () => {
  if (!ytTitleBox.value) return;
  await navigator.clipboard.writeText(ytTitleBox.value);
  showToast("Title copied!", "ok");
});

copyDescBtn.addEventListener("click", async () => {
  if (!ytDescBox.value) return;
  await navigator.clipboard.writeText(ytDescBox.value);
  showToast("Description copied!", "ok");
});

function updateCapCount() {
  if (capCharCount) {
    capCharCount.textContent = `(${fbCaptionInput.value.length} chars)`;
  }
}

fbCaptionInput.addEventListener("input", updateCapCount);

document.querySelectorAll(".chip-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const tag = btn.dataset.tag;
    if (!fbCaptionInput.value.includes(tag)) {
      fbCaptionInput.value = fbCaptionInput.value.trim()
        ? `${fbCaptionInput.value.trim()} ${tag}`
        : tag;
      updateCapCount();
    }
  });
});

capBothBtn.addEventListener("click", () => {
  const t = ytTitleBox.value.trim();
  const d = ytDescBox.value.trim();
  fbCaptionInput.value = d ? `${t}\n\n${d}` : t;
  updateCapCount();
});

capTitleBtn.addEventListener("click", () => {
  fbCaptionInput.value = ytTitleBox.value.trim();
  updateCapCount();
});

capDescBtn.addEventListener("click", () => {
  fbCaptionInput.value = ytDescBox.value.trim();
  updateCapCount();
});

if (fbPostAllBtn) {
  fbPostAllBtn.addEventListener("click", async () => {
    if (!currentVideo) {
      showToast("Fetch a YouTube video first");
      return;
    }
    const validProfiles = fbProfiles.filter((p) => p.has_token);
    if (validProfiles.length === 0) {
      showToast("Save at least one Facebook Page profile first");
      return;
    }
    const caption = fbCaptionInput.value.trim();
    for (const p of validProfiles) {
      try {
        const res = await fetch("/api/fb/post-reel", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            url: currentVideo.webpage_url,
            title: `${currentVideo.title} → ${p.name}`,
            caption,
            profile_id: p.id,
            format_selector: fbQualitySelect ? fbQualitySelect.value : "",
            remix: antiReuseToggle ? antiReuseToggle.checked : false,
            watermark: watermarkInput ? watermarkInput.value.trim() : "",
          }),
        });
        const data = await res.json();
        if (res.ok) {
          jobsSection.classList.remove("hidden");
          createJobRow(data.job_id, `FB Reel (${p.name}): ${currentVideo.title}`);
          pollJob(data.job_id);
        }
      } catch {
        // continue
      }
    }
    showToast(`Queued Reel for ${validProfiles.length} page(s)!`, "ok");
  });
}

fbPostBtn.addEventListener("click", async () => {
  if (!currentVideo) {
    showToast("Fetch a YouTube video first");
    return;
  }
  const caption = fbCaptionInput.value.trim();
  const profile_id = fbProfileSelect.value || null;
  const page_id = fbPageIdInput.value.trim();
  const page_token = fbPageTokenInput.value.trim();

  try {
    const res = await fetch("/api/fb/post-reel", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url: currentVideo.webpage_url,
        title: currentVideo.title,
        caption,
        profile_id,
        page_id,
        page_token,
        format_selector: fbQualitySelect ? fbQualitySelect.value : "",
        remix: antiReuseToggle ? antiReuseToggle.checked : false,
        watermark: watermarkInput ? watermarkInput.value.trim() : "",
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to start Reel upload");

    jobsSection.classList.remove("hidden");
    createJobRow(data.job_id, `FB Reel: ${currentVideo.title}`);
    pollJob(data.job_id);
    showToast("Downloading & posting to Facebook Reel...", "ok");
  } catch (err) {
    showToast(err.message);
  }
});

async function loadPersistedJobs() {
  try {
    const res = await fetch("/api/jobs");
    const data = await res.json();
    const list = data.jobs || [];
    if (list.length === 0) return;

    jobsSection.classList.remove("hidden");
    // Render oldest first so prepend puts newest on top
    list.slice().reverse().forEach((job) => {
      if (document.getElementById(`job-${job.job_id}`)) return;
      createJobRow(job.job_id, job.title || "Download");
      const row = document.getElementById(`job-${job.job_id}`);
      const pct = job.percent ?? 0;
      row.querySelector(".job-pct").textContent = `${pct}%`;
      row.querySelector(".progress-fill").style.width = `${pct}%`;

      if (job.status === "completed") {
        if (job.reel_url) {
          row.querySelector(".job-stats").textContent = "Published to Facebook Reels!";
          row.querySelector(".job-action").innerHTML =
            `<a class="ghost-btn small" href="${job.reel_url}" target="_blank" rel="noopener">View Reel</a>`;
        } else {
          row.querySelector(".job-stats").textContent = `Ready (${job.filesize || "Done"})`;
          row.querySelector(".job-action").innerHTML =
            `<a class="ghost-btn small" href="/api/file/${job.job_id}">Save File</a>`;
        }
      } else if (job.status === "error") {
        row.querySelector(".job-stats").textContent = `Error: ${job.error}`;
      } else {
        // Still running in background -> resume live polling!
        pollJob(job.job_id);
      }
    });
  } catch {
    // ignore
  }
}

loadFbProfiles();
loadPersistedJobs();

// Dismiss splash loading page smoothly
if (splashScreen) {
  setTimeout(() => splashScreen.classList.add("fade-out"), 650);
}

// Auto-fetch if opened via Android Share Intent (?url=...)
const sharedParam = new URLSearchParams(window.location.search).get("url");
if (sharedParam) {
  urlInput.value = sharedParam;
  fetchForm.requestSubmit();
}

// Bottom Navigation Bar
const bnavBtns = document.querySelectorAll(".bnav-btn");
const viewDownload = document.getElementById("view-download");
const viewQueue = document.getElementById("view-queue");
const viewSaved = document.getElementById("view-saved");
const queueBadge = document.getElementById("queue-badge");

function switchNav(target) {
  bnavBtns.forEach((b) => b.classList.toggle("active", b.dataset.nav === target));
  viewDownload.classList.toggle("hidden", target !== "download" && target !== "fb");
  viewQueue.classList.toggle("hidden", target !== "queue");
  viewSaved.classList.toggle("hidden", target !== "saved");

  if (target === "fb") {
    videoSection.classList.remove("hidden");
    const fbTab = document.querySelector('.tab-btn[data-tab="fb-reel"]');
    if (fbTab) fbTab.click();
  } else if (target === "download") {
    const vidTab = document.querySelector('.tab-btn[data-tab="video"]');
    if (vidTab) vidTab.click();
  } else if (target === "saved") {
    loadHistory();
  }
}

bnavBtns.forEach((btn) => {
  btn.addEventListener("click", () => switchNav(btn.dataset.nav));
});

function updateQueueBadge() {
  if (!queueBadge) return;
  const count = activePolls.size;
  queueBadge.textContent = String(count);
  queueBadge.classList.toggle("hidden", count === 0);
}
setInterval(updateQueueBadge, 800);

// PWA Service Worker & Install Prompt
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}

let deferredPrompt = null;
const installBtn = document.getElementById("install-app-btn");

window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  deferredPrompt = e;
  if (installBtn) installBtn.classList.remove("hidden");
});

if (installBtn) {
  installBtn.addEventListener("click", async () => {
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    await deferredPrompt.userChoice;
    deferredPrompt = null;
    installBtn.classList.add("hidden");
  });
}
