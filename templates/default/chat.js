const $ = (q) => document.querySelector(q);
const log = $("main"),
  input = $("textarea"),
  send = $("#send"),
  statusBox = $("#status");
const attachBtn = $("#attach"),
  fileInput = $("#file"),
  previews = $("#previews");
const homeView = $("#home-view"),
  badge = $("#stage-badge"),
  hint = $("#stage-hint"),
  speech = $("#speech"),
  speechBody = $("#speech-body"),
  speechText = $("#speech-text");
const clockDate = $("#clock-date"),
  clockTime = $("#clock-time");
const weatherIcon = $("#weather-icon"),
  weatherTemp = $("#weather-temp"),
  weatherLines = $("#weather-lines");
const chickWrap = $("#chick-wrap"),
  chickMover = $("#chick-mover"),
  chickCanvas = $("#chick-canvas");
const chickCtx = chickCanvas.getContext("2d");
chickCtx.imageSmoothingEnabled = false;
const sheetBackdrop = $("#sheet-backdrop"),
  sheetTitle = $("#sheet-title"),
  sheetBody = $("#sheet-body"),
  sheetClose = $("#sheet-close");
const tabHome = $("#tab-home"),
  tabChat = $("#tab-chat"),
  modelPill = $("#model-pill");

const GREETING = "お呼びですか？ ご用件をお聞かせください。";
const MAX_IMAGES = 4,
  MAX_DIM = 1600;
const DAYS = ["日", "月", "火", "水", "木", "金", "土"];

let busy = false,
  ready = false,
  timer,
  last = "",
  attempt = null;
let loadedOnce = false,
  lastSpokenKey = "",
  typeTimer = null,
  fullSpeechText = "";
let pendingImages = [],
  happyUntil = 0,
  homeInfo = { weather: null, health: null, models: [] };
const FALLBACK_MODELS = [
  {
    id: "default",
    label: "既定（自動）",
    short: "自動",
    note: "Hermes本体の設定に従う",
  },
];
let selectedModel = (() => {
  try {
    return localStorage.getItem("spaces_model") || "default";
  } catch {
    return "default";
  }
})();

// Pixel-art sprite sheet animation engine (6 cols x 4 rows, 32x32 each)
const chickSheet = new Image();
let sheetReady = false;
chickSheet.onload = () => {
  sheetReady = true;
  drawSprite(0, 0);
};
chickSheet.src = "/chick-sheet.png?v=8";

const ANIMS = {
  idle: { row: 0, cols: [0, 1, 2, 3, 4, 5], ms: 280 },
  play: { row: 1, cols: [0, 1, 2, 3, 4, 5], ms: 220 },
  speaking: { row: 2, cols: [0, 1, 2, 3, 4, 5], ms: 130 },
  thinking: { row: 3, cols: [0, 1, 2], ms: 320 },
  happy: { row: 3, cols: [3, 4, 5, 4], ms: 150 },
};
let animMode = "idle",
  animIdx = 0,
  lastFrameTs = 0,
  roamTimer = null,
  playUntil = 0,
  roamPos = 0;

function drawSprite(col, row) {
  if (!sheetReady) return;
  chickCtx.clearRect(0, 0, 32, 32);
  chickCtx.drawImage(chickSheet, col * 32, row * 32, 32, 32, 0, 0, 32, 32);
}

function scheduleRoam() {
  clearTimeout(roamTimer);
  roamTimer = setTimeout(
    () => {
      const now = performance.now();
      if (homeView.dataset.state === "idle" && now > happyUntil) {
        // Gently waddle around the rug (-22px, 0, +22px) while playing row 1 animation
        const spots = [-22, 0, 22];
        const next = spots[Math.floor(Math.random() * spots.length)];
        roamPos = next;
        chickMover.style.transform = `translateX(${roamPos}px)`;
        playUntil = now + 1900;
      }
      scheduleRoam();
    },
    3200 + Math.random() * 2400,
  );
}

function spriteLoop(ts) {
  const state = homeView.dataset.state || "idle";
  const mode =
    ts < happyUntil
      ? "happy"
      : state === "speaking"
        ? "speaking"
        : state === "thinking"
          ? "thinking"
          : ts < playUntil
            ? "play"
            : "idle";
  if (mode !== animMode) {
    animMode = mode;
    animIdx = 0;
    lastFrameTs = 0;
    if (mode === "speaking" || mode === "thinking") {
      roamPos = 0;
      chickMover.style.transform = "translateX(0px)";
    }
  }
  const spec = ANIMS[mode];
  if (ts - lastFrameTs >= spec.ms) {
    lastFrameTs = ts;
    drawSprite(spec.cols[animIdx % spec.cols.length], spec.row);
    animIdx++;
  }
  requestAnimationFrame(spriteLoop);
}

function wmoInfo(code) {
  if (code === 0) return ["☀", "快晴"];
  if (code <= 2) return ["🌤", "晴れ"];
  if (code === 3) return ["☁", "くもり"];
  if (code === 45 || code === 48) return ["🌫", "霧"];
  if (code >= 51 && code <= 67) return ["🌧", "雨"];
  if (code >= 71 && code <= 77) return ["❄", "雪"];
  if (code >= 80 && code <= 82) return ["🌦", "にわか雨"];
  if (code >= 95) return ["⛈", "雷雨"];
  return ["☁", "くもり"];
}

function updateClock() {
  const now = new Date();
  const m = now.getMonth() + 1,
    d = now.getDate(),
    w = DAYS[now.getDay()];
  const hh = String(now.getHours()).padStart(2, "0");
  const mm = String(now.getMinutes()).padStart(2, "0");
  clockDate.textContent = `${m}月${d}日 (${w})`;
  clockTime.textContent = `${hh}:${mm}`;
}

function renderWeather() {
  const w = homeInfo.weather;
  if (!w) {
    weatherIcon.textContent = "☁";
    weatherTemp.textContent = "--°";
    weatherLines.replaceChildren();
    const d = document.createElement("div");
    d.textContent = "天気未設定・取得待ち";
    weatherLines.append(d);
    return;
  }
  const [ic] = wmoInfo(w.code);
  weatherIcon.textContent = ic;
  weatherTemp.textContent = w.temp != null ? `${Math.round(w.temp)}°` : "--°";
  weatherLines.replaceChildren();
  const labels = ["今日", "明日"];
  (w.days || []).slice(0, 2).forEach((day, i) => {
    const [dic, dtxt] = wmoInfo(day.code);
    const row = document.createElement("div");
    const hi = day.max != null ? Math.round(day.max) : "--";
    const lo = day.min != null ? Math.round(day.min) : "--";
    row.textContent = `${labels[i]} ${dic}${dtxt} ${hi}°/${lo}°`;
    weatherLines.append(row);
  });
}

async function loadHomeInfo() {
  try {
    if (!sessionStorage.getItem("spaces")) return;
    const r = await fetch("/api/home", {
      headers: { Authorization: "Bearer " + sessionStorage.getItem("spaces") },
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    });
    if (!r.ok) return;
    homeInfo = await r.json();
    $("#btn-health").hidden = !homeInfo.health;
    renderWeather();
    updateModelBadge();
  } catch {}
}

function getModels() {
  return Array.isArray(homeInfo.models) && homeInfo.models.length
    ? homeInfo.models
    : FALLBACK_MODELS;
}

function updateModelBadge() {
  const list = getModels();
  const cur = list.find((m) => m.id === selectedModel) || list[0];
  selectedModel = cur.id;
  modelPill.textContent = cur.short || cur.label;
}

function showModelSheet() {
  const list = getModels();
  sheetTitle.textContent = "モデルを選択";
  sheetBody.replaceChildren();
  for (const m of list) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "model-opt" + (m.id === selectedModel ? " selected" : "");
    const main = document.createElement("div");
    main.className = "model-opt-main";
    const title = document.createElement("span");
    title.className = "model-opt-title";
    title.textContent = m.label;
    const note = document.createElement("span");
    note.className = "model-opt-note";
    note.textContent = m.note || "";
    main.append(title, note);
    const check = document.createElement("span");
    check.className = "model-opt-check";
    check.textContent = m.id === selectedModel ? "✓" : "";
    btn.append(main, check);
    btn.onclick = () => {
      selectedModel = m.id;
      try {
        localStorage.setItem("spaces_model", selectedModel);
      } catch {}
      updateModelBadge();
      sheetBackdrop.hidden = true;
    };
    sheetBody.append(btn);
  }
  sheetBackdrop.hidden = false;
}

function openSheet(title, rows) {
  sheetTitle.textContent = title;
  sheetBody.replaceChildren();
  for (const [k, v] of rows) {
    const div = document.createElement("div");
    div.className = "sheet-row";
    const s = document.createElement("span");
    s.textContent = k;
    const b = document.createElement("strong");
    b.textContent = v;
    div.append(s, b);
    sheetBody.append(div);
  }
  sheetBackdrop.hidden = false;
}

function showWeatherSheet() {
  const w = homeInfo.weather;
  if (!w) {
    openSheet("天気", [
      ["状態", "天気は地域設定が必要です。設定済みの場合は更新してください。"],
    ]);
    return;
  }
  const [ic, txt] = wmoInfo(w.code);
  const rows = [
    ["現在", `${ic} ${txt}  ${w.temp != null ? w.temp.toFixed(1) : "--"}℃`],
    ["湿度 / 風速", `${w.humidity ?? "--"}% / ${w.wind ?? "--"} km/h`],
  ];
  const labels = ["今日", "明日"];
  (w.days || []).slice(0, 2).forEach((day, i) => {
    const [dic, dtxt] = wmoInfo(day.code);
    rows.push([
      labels[i],
      `${dic} ${dtxt}  ${Math.round(day.max)}℃ / ${Math.round(day.min)}℃（降水 ${day.pop ?? "--"}%）`,
    ]);
  });
  openSheet(`${w.area || "地域"}の天気`, [...rows, ["提供", "Open-Meteo.com"]]);
}

function showHealthSheet() {
  const h = homeInfo.health;
  if (!h) {
    openSheet("健康データ", [["状態", "まだ記録がありません。"]]);
    return;
  }
  const rows = [
    [
      "最新記録",
      String(h.measured_at || "")
        .slice(0, 16)
        .replace("T", " "),
    ],
    [
      "体重",
      h.weight_kg != null ? `${Number(h.weight_kg).toFixed(1)} kg` : "--",
    ],
    [
      "体脂肪率",
      h.body_fat_percent != null
        ? `${Number(h.body_fat_percent).toFixed(1)} %`
        : "--",
    ],
    ["BMI", h.bmi != null ? `${Number(h.bmi).toFixed(1)}` : "--"],
  ];
  openSheet("健康データ（最新）", rows);
}

function setTab(tab) {
  document.body.dataset.tab = tab;
  tabHome.classList.toggle("active", tab === "home");
  tabChat.classList.toggle("active", tab === "chat");
  tabHome.setAttribute("aria-pressed", String(tab === "home"));
  tabChat.setAttribute("aria-pressed", String(tab === "chat"));
  if (tab === "chat") log.scrollTop = log.scrollHeight;
}

function triggerHappy() {
  happyUntil = performance.now() + 1200;
}

function controls() {
  const hasPayload = !!input.value.trim() || pendingImages.length > 0;
  send.disabled = busy || !ready || !hasPayload;
  attachBtn.disabled = busy || pendingImages.length >= MAX_IMAGES;
  input.style.height = "auto";
  input.style.height = input.scrollHeight + "px";
}

function renderPreviews() {
  previews.replaceChildren();
  pendingImages.forEach((src, idx) => {
    const wrap = document.createElement("div");
    wrap.className = "preview-item";
    const img = document.createElement("img");
    img.src = src;
    img.alt = "添付画像";
    const rm = document.createElement("button");
    rm.type = "button";
    rm.className = "preview-remove";
    rm.setAttribute("aria-label", "画像を削除");
    rm.textContent = "×";
    rm.onclick = () => {
      pendingImages.splice(idx, 1);
      renderPreviews();
      controls();
    };
    wrap.append(img, rm);
    previews.append(wrap);
  });
}

function compressImage(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      try {
        let { naturalWidth: w, naturalHeight: h } = img;
        if (w > MAX_DIM || h > MAX_DIM) {
          const scale = MAX_DIM / Math.max(w, h);
          w = Math.max(1, Math.round(w * scale));
          h = Math.max(1, Math.round(h * scale));
        }
        const canvas = document.createElement("canvas");
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(img, 0, 0, w, h);
        resolve(canvas.toDataURL("image/jpeg", 0.82));
      } catch (e) {
        reject(e);
      } finally {
        URL.revokeObjectURL(url);
      }
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(Error("image"));
    };
    img.src = url;
  });
}

async function addFiles(fileList) {
  const files = [...fileList].filter((f) => f.type.startsWith("image/"));
  if (!files.length) return;
  const remain = MAX_IMAGES - pendingImages.length;
  if (remain <= 0) {
    statusBox.textContent = `画像は1回につき最大${MAX_IMAGES}枚まで添付できます。`;
    return;
  }
  statusBox.textContent = "画像を準備中…";
  try {
    for (const f of files.slice(0, remain)) {
      pendingImages.push(await compressImage(f));
    }
    statusBox.textContent =
      files.length > remain
        ? `画像は最大${MAX_IMAGES}枚まで添付できます。`
        : "";
  } catch {
    statusBox.textContent =
      "画像を読み込めませんでした。別の画像でお試しください。";
  }
  renderPreviews();
  controls();
}

function stopTyping(finish = false) {
  if (typeTimer) {
    clearTimeout(typeTimer);
    typeTimer = null;
  }
  if (finish && fullSpeechText) {
    speechText.textContent = fullSpeechText;
    speechBody.scrollTop = speechBody.scrollHeight;
  }
}

function setStageState(mode, label, sub) {
  homeView.dataset.state = mode;
  badge.textContent = label;
  hint.textContent = sub;
}

function showThinking() {
  stopTyping(false);
  fullSpeechText = "";
  setStageState("thinking", "考え中", "お返事を考えています");
  const dots = document.createElement("span");
  dots.className = "thinking-dots";
  dots.setAttribute("aria-hidden", "true");
  dots.append(
    document.createElement("i"),
    document.createElement("i"),
    document.createElement("i"),
  );
  speechText.replaceChildren(
    document.createTextNode("少々お待ちください"),
    dots,
  );
}

function showGreeting() {
  stopTyping(false);
  fullSpeechText = GREETING;
  setStageState("idle", "待機中", "");
  speechText.textContent = GREETING;
}

function speakText(text, animate) {
  stopTyping(false);
  fullSpeechText = text;
  const reduced = window.matchMedia?.(
    "(prefers-reduced-motion: reduce)",
  ).matches;
  if (!animate || reduced) {
    setStageState("idle", "待機中", "");
    speechText.textContent = text;
    speechBody.scrollTop = 0;
    return;
  }
  const chars = Array.from(text);
  const total = chars.length;
  const step = total > 160 ? Math.ceil(total / 75) : total > 80 ? 2 : 1;
  const delay = total <= 35 ? 28 : 26;
  let idx = 0;
  setStageState("speaking", "話し中", "タップで全文");
  speechText.textContent = "";
  function tick() {
    idx = Math.min(total, idx + step);
    speechText.textContent = chars.slice(0, idx).join("");
    speechBody.scrollTop = speechBody.scrollHeight;
    if (idx < total) {
      typeTimer = setTimeout(tick, delay);
    } else {
      typeTimer = null;
      setStageState("idle", "待機中", "");
    }
  }
  tick();
}

speech.onclick = () => {
  if (typeTimer) {
    stopTyping(true);
    setStageState("idle", "待機中", "");
  }
};

async function request(options = {}) {
  const r = await fetch("/api/chat", {
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(25000),
    ...options,
    headers: {
      ...options.headers,
      Authorization: "Bearer " + (sessionStorage.getItem("spaces") || ""),
    },
  });
  if (r.status === 403) {
    sessionStorage.removeItem("spaces");
    $("dialog").showModal();
    throw Error();
  }
  if (!r.ok || !r.headers.get("content-type")?.includes("application/json"))
    throw Error();
  return r.json();
}

function updateStage(rows) {
  const latest = rows.at(-1);
  if (!latest) {
    lastSpokenKey = "";
    showGreeting();
    return;
  }
  if (latest.status === "pending") {
    showThinking();
    return;
  }
  const answered = [...rows].reverse().find((r) => r.answer);
  if (!answered) {
    if (latest.status === "unknown") {
      stopTyping(false);
      setStageState("error", "要確認", "");
      speechText.textContent =
        "応答を確認できませんでした。操作の再依頼前に結果をご確認ください。";
    } else {
      showGreeting();
    }
    return;
  }
  const spokenKey = answered.id + ":" + answered.answer;
  if (spokenKey !== lastSpokenKey) {
    const shouldAnimate = loadedOnce;
    lastSpokenKey = spokenKey;
    speakText(answered.answer, shouldAnimate);
  } else if (homeView.dataset.state === "thinking") {
    speakText(answered.answer, false);
  }
}

function show(rows) {
  const nearEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 100;
  const key = JSON.stringify(rows);
  if (key === last) return;
  last = key;
  log.replaceChildren();
  if (!rows.length) {
    const empty = document.createElement("div");
    empty.className = "log-empty";
    empty.textContent = "これまでのやり取りはここに残ります";
    log.append(empty);
  } else {
    for (const row of rows) {
      const imgs = Array.isArray(row.images) ? row.images : [];
      if (row.text || imgs.length) {
        const me = document.createElement("article");
        me.className = "me";
        if (row.text) {
          const p = document.createElement("div");
          p.textContent = row.text;
          me.append(p);
        }
        if (imgs.length) {
          const gal = document.createElement("div");
          gal.className = "msg-images";
          for (const src of imgs) {
            const im = document.createElement("img");
            im.src = src;
            im.alt = "添付画像";
            gal.append(im);
          }
          me.append(gal);
        }
        log.append(me);
      }
      if (row.answer) {
        const item = document.createElement("article");
        item.dataset.author = document.querySelector(".speech-name").textContent;
        item.textContent = row.answer;
        log.append(item);
      }
    }
  }
  if (nearEnd) log.scrollTop = log.scrollHeight;
  updateStage(rows);
  loadedOnce = true;
}

async function sync(submit = false) {
  if (busy) return;
  busy = true;
  clearTimeout(timer);
  controls();
  let sent = false;
  try {
    if (submit) {
      const text = input.value.trim();
      const images = [...pendingImages];
      const model = selectedModel || "default";
      const sig = JSON.stringify([text, images, model]);
      if (attempt?.sig !== sig)
        attempt = { text, images, model, sig, id: crypto.randomUUID() };
      statusBox.textContent = "";
      showThinking();
      await request({
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id: attempt.id,
          text: attempt.text,
          images: attempt.images,
          model: attempt.model,
        }),
      });
      sent = true;
    }
    const rows = await request();
    if (sent || rows.some((r) => r.id === attempt?.id)) {
      if (input.value.trim() === attempt?.text) input.value = "";
      pendingImages = [];
      renderPreviews();
      attempt = null;
      log.scrollTop = log.scrollHeight;
    }
    show(rows);
    const state = rows.at(-1)?.status;
    ready = state !== "pending";
    statusBox.textContent =
      state === "unknown"
        ? "応答を確認できませんでした。操作の再依頼前に結果をご確認ください。"
        : "";
    if (!ready) timer = setTimeout(() => sync(), 1600);
  } catch {
    ready = false;
    setStageState("error", "通信エラー", "");
    statusBox.textContent = $("dialog").open
      ? "専用トークンを入力してください。"
      : "送受信に失敗しました。更新して状態を確認してください。";
  } finally {
    busy = false;
    controls();
  }
}

attachBtn.onclick = () => fileInput.click();
$("#btn-model").onclick = showModelSheet;
modelPill.onclick = (e) => {
  e.stopPropagation();
  showModelSheet();
};
$("#btn-weather").onclick = showWeatherSheet;
$("#weather-card").onclick = showWeatherSheet;
$("#btn-health").onclick = showHealthSheet;
$("#btn-pet").onclick = triggerHappy;
chickWrap.onclick = triggerHappy;
chickWrap.onkeydown = (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    triggerHappy();
  }
};
$("#btn-history").onclick = () => setTab("chat");
tabHome.onclick = () => setTab("home");
tabChat.onclick = () => setTab("chat");
$("#refresh").onclick = () => {
  sync();
  loadHomeInfo();
};
$("#refresh-chat").onclick = () => sync();
sheetClose.onclick = () => {
  sheetBackdrop.hidden = true;
};
sheetBackdrop.onclick = (e) => {
  if (e.target === sheetBackdrop) sheetBackdrop.hidden = true;
};
fileInput.onchange = () => {
  addFiles(fileInput.files);
  fileInput.value = "";
};
input.addEventListener("paste", (e) => {
  const items = [...(e.clipboardData?.items || [])]
    .filter((i) => i.type.startsWith("image/"))
    .map((i) => i.getAsFile())
    .filter(Boolean);
  if (items.length) {
    e.preventDefault();
    addFiles(items);
  }
});
input.oninput = controls;
$("form").onsubmit = (e) => {
  e.preventDefault();
  if (!send.disabled) sync(true);
};
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) {
    sync();
    loadHomeInfo();
  }
});
window.visualViewport?.addEventListener("resize", () => {
  if (visualViewport.scale === 1)
    document.body.style.height = visualViewport.height + "px";
});
if ("serviceWorker" in navigator)
  navigator.serviceWorker.register("/sw.js").catch(() => {});
updateClock();
setInterval(updateClock, 10000);
renderWeather();
updateModelBadge();
loadHomeInfo();
sync();
scheduleRoam();
requestAnimationFrame(spriteLoop);
$("#login").onclick = () => {
  sessionStorage.setItem("spaces", $("dialog input").value.trim());
  $("dialog input").value = "";
  $("dialog").close();
  loadHomeInfo();
  sync();
};
