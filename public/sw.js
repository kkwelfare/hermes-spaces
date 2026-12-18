self.addEventListener("fetch", (event) => {
  if (event.request.mode === "navigate")
    event.respondWith(
      fetch(event.request).catch(
        () =>
          new Response("オフラインです。接続後に再読み込みしてください。", {
            headers: { "Content-Type": "text/plain;charset=utf-8" },
          }),
      ),
    );
});
