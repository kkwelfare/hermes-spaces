import asyncio
import json
import secrets
import subprocess
import tempfile
import uuid
from pathlib import Path

from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer

from bridge import create


async def test(tmp):
    seen = []
    payloads = []

    async def echo(r):
        data = await r.json()
        payloads.append(data)
        seen.append(r.headers["X-Hermes-Session-Id"])
        await asyncio.sleep(0.15)
        return web.json_response(
            {
                "choices": [
                    {
                        "message": {
                            "content": "echo: "
                            + str(data["messages"][0]["content"])[:40]
                        }
                    }
                ]
            }
        )

    async def options(r):
        return web.json_response(
            {
                "providers": [
                    {"slug": "fixture", "authenticated": True, "models": ["demo"]},
                    {"slug": "disabled", "models": ["hidden"]},
                ]
            }
        )

    stub = web.Application()
    stub.router.add_get("/api/model/options", options)
    stub.router.add_post("/v1/chat/completions", echo)
    token = secrets.token_urlsafe(32)
    async with TestServer(stub) as upstream, ClientSession() as c:
        from aiohttp.test_utils import unused_port

        port = unused_port()
        app = create(
            tmp / "history.db",
            token,
            secrets.token_urlsafe(),
            str(upstream.make_url("/v1/chat/completions")),
            f"http://127.0.0.1:{port}",
        )
        async with TestServer(app, port=port) as srv:
            base = str(srv.make_url("/"))
            url = base + "api/chat"

            def headers(aud):
                return {
                    "Authorization": "Bearer " + (token if aud == "spaces" else aud),
                    "Origin": base[:-1],
                }

            assert (await c.get(url)).status == 403
            assert (await c.get(url, headers=headers("wrong"))).status == 403
            h = headers("spaces")
            assert (
                await c.post(
                    url, headers={**h, "Origin": "https://wrong.invalid"}, json={}
                )
            ).status == 403
            assert (await c.get(url, headers=h)).status == 200 and not seen
            assert (await c.get(base + "api/home")).status == 403
            home = await (await c.get(base + "api/home", headers=h)).json()
            assert home["health"] is home["weather"] is None and [
                m["id"] for m in home["models"]
            ] == ["default", "fixture:demo"]
            for extra in (
                {"model": "unlisted"},
                {"images": ["https://example.invalid/photo"]},
            ):
                assert (
                    await c.post(
                        url,
                        headers=h,
                        json={"text": "test", "id": str(uuid.uuid4()), **extra},
                    )
                ).status == 400
            print("auth, origin, no chat on open: PASS")
            await browser(c, tmp, base, h, seen)
            assert (
                payloads[0]["model"] == "demo" and payloads[0]["provider"] == "fixture"
            )
            assert payloads[2]["messages"][0]["content"][0]["type"] == "image_url"
            body = {"id": str(uuid.uuid4()), "text": "test"}
            for _ in range(2):
                assert (await c.post(url, headers=h, json=body)).status == 202
            await asyncio.sleep(0.35)
            assert len(seen) == 4 and len(set(seen)) == 1
            print("duplicate suppressed, one session: PASS")


async def browser(c, tmp, base, h, seen):
    proc = subprocess.Popen(
        [
            "google-chrome",
            "--headless",
            "--disable-background-networking",
            "--no-first-run",
            "--remote-debugging-port=0",
            "--user-data-dir=" + str(tmp),
            "about:blank",
        ],
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(80):
            if (tmp / "DevToolsActivePort").exists():
                break
            await asyncio.sleep(0.1)
        port = (tmp / "DevToolsActivePort").read_text().splitlines()[0]
        pages = await (await c.get("http://127.0.0.1:" + port + "/json/list")).json()
        async with c.ws_connect(
            next(p["webSocketDebuggerUrl"] for p in pages if p["type"] == "page")
        ) as ws:
            serial = 0

            async def call(method, **params):
                nonlocal serial
                serial += 1
                await ws.send_json(dict(id=serial, method=method, params=params))
                while True:
                    msg = await asyncio.wait_for(ws.receive_json(), 5)
                    if msg.get("id") == serial:
                        return msg["result"]

            async def js(x):
                return (
                    await call("Runtime.evaluate", expression=x, returnByValue=True)
                )["result"].get("value")

            await call("Network.enable")
            await call(
                "Emulation.setDeviceMetricsOverride",
                width=390,
                height=844,
                deviceScaleFactor=2,
                mobile=True,
            )
            await call("Page.navigate", url=base)
            await asyncio.sleep(0.9)
            assert await js('document.querySelector("dialog").open')
            await js(
                'document.querySelector("dialog input").value='
                + json.dumps(h["Authorization"][7:])
                + ';document.querySelector("#login").click()'
            )
            await asyncio.sleep(0.5)
            assert not seen and await js('document.querySelector("section")!==null'), (
                await js("document.body.innerText")
            )
            assert await js(
                'sheetReady && document.querySelector("#btn-health").hidden'
            )
            assert await js(
                'document.querySelector("#btn-pet").click();happyUntil>performance.now()'
            )
            assert await js('tabChat.click();document.body.dataset.tab==="chat"')
            assert await js(
                'tabHome.click();showModelSheet();document.querySelectorAll(".model-opt")[1].click();selectedModel==="fixture:demo"'
            )
            for i in range(2):
                await js(
                    f'input.value="こんにちは{i}";input.dispatchEvent(new Event("input"));send.click()'
                )
                await asyncio.sleep(2.1)
                assert "echo: こんにちは" + str(i) in await js(
                    "document.body.innerText"
                ), await js("document.body.innerText")
                await call("Page.reload")
                await asyncio.sleep(0.7)
                assert await js('document.querySelectorAll("article").length') == 2 * (
                    i + 1
                )
                assert await js("document.documentElement.scrollWidth<=390")
            assert await js(
                'pendingImages.push(chickCanvas.toDataURL("image/jpeg"));controls();send.click();true'
            )
            await asyncio.sleep(2.2)
            assert await js(
                'document.querySelector(".msg-images img").naturalWidth===32'
            )
            print("Sprite, interaction, model, image: PASS")
            print("Chrome 390px / 2 echo turns / reload / layout: PASS")
    finally:
        proc.terminate()
        proc.wait(timeout=8)


if __name__ == "__main__":
    asyncio.run(test(Path(tempfile.mkdtemp())))
