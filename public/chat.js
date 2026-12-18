const $ = (q) => document.querySelector(q),
  log = $("main"),
  input = $("textarea"),
  send = $("#send"),
  statusBox = $("#status");
let busy = false,
  ready = false,
  timer,
  last = "",
  attempt = null;
function controls() {
  send.disabled = busy || !ready || !input.value.trim();
  input.style.height = "auto";
  input.style.height = input.scrollHeight + "px";
}
async function request(options = {}) {
  const r = await fetch("/api/chat", {
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(15000),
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
function show(rows) {
  const nearEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 100;
  const key = JSON.stringify(rows);
  if (key === last) return;
  last = key;
  log.replaceChildren();
  if (!rows.length)
    log.innerHTML =
      '<section><img src="/192.png" alt="">お呼びですか？</section>';
  for (const row of rows) {
    for (const [cls, text] of [
      ["me", row.text],
      ["", row.answer],
    ])
      if (text) {
        const item = document.createElement("article");
        item.className = cls;
        item.textContent = text;
        log.append(item);
      }
  }
  if (nearEnd) log.scrollTop = log.scrollHeight;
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
      if (attempt?.text !== text) attempt = { text, id: crypto.randomUUID() };
      statusBox.textContent = "送信中…";
      await request({
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(attempt),
      });
      sent = true;
    }
    const rows = await request();
    if (sent || rows.some((r) => r.id === attempt?.id)) {
      if (input.value.trim() === attempt.text) input.value = "";
      attempt = null;
      log.scrollTop = log.scrollHeight;
    }
    show(rows);
    const state = rows.at(-1)?.status;
    ready = state !== "pending";
    statusBox.textContent = !ready
      ? "返信を作成中…"
      : state === "unknown"
        ? "応答を確認できませんでした。操作の再依頼前に結果をご確認ください。"
        : "";
    if (!ready) timer = setTimeout(() => sync(), 1600);
  } catch {
    ready = false;
    statusBox.textContent =
      "通信を確認できません。右上の ↻ で再確認してください。認証切れの場合は再読み込みしてください。";
  } finally {
    busy = false;
    controls();
  }
}
input.oninput = controls;
$("form").onsubmit = (e) => {
  e.preventDefault();
  if (!send.disabled) sync(true);
};
$("#refresh").onclick = () => sync();
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) sync();
});
window.visualViewport?.addEventListener("resize", () => {
  if (visualViewport.scale === 1)
    document.body.style.height = visualViewport.height + "px";
});
if ("serviceWorker" in navigator)
  navigator.serviceWorker.register("/sw.js").catch(() => {});
sync();
$("#login").onclick = () => {
  sessionStorage.setItem("spaces", $("dialog input").value.trim());
  $("dialog input").value = "";
  $("dialog").close();
  sync();
};
