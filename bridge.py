"""One private chat per profile. No browser-supplied upstream URLs or session IDs."""

import asyncio
import html
import json
import os
import re
import secrets
import sqlite3
import uuid
from pathlib import Path

import aiohttp
from aiohttp import web

PUBLIC = Path(__file__).parent / "public"


def create(
    path, token, api_key, endpoint, origin, name="Hermes", theme="night", icon=None
):
    if (
        not api_key
        or not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token)
        or token == api_key
    ):
        raise ValueError("Set a separate random SPACES_TOKEN and API_SERVER_KEY")
    if not re.fullmatch(
        r"https://[a-zA-Z0-9.-]+(:[0-9]+)?|http://127[.]0[.]0[.]1:[0-9]+", origin
    ):
        raise ValueError("Use an HTTPS origin or loopback, without a trailing slash")
    if icon:
        image = Path(icon).read_bytes()
        if not image.startswith(bytes.fromhex("89504e470d0a1a0a")):
            raise ValueError("Expected PNG")
    db = sqlite3.connect(path)
    db.execute(
        "create table if not exists turns(id text primary key, text text, answer text, status text, sid text)"
    )
    with db:
        db.execute("update turns set status='unknown' where status='pending'")
    jobs = set()

    async def finish(uid, text, sid):
        status, answer = "unknown", None
        try:
            headers = {
                "Authorization": "Bearer " + api_key,
                "X-Hermes-Session-Id": sid,
                "Idempotency-Key": uid,
            }
            data = {
                "model": "hermes-agent",
                "stream": False,
                "messages": [{"role": "user", "content": text}],
            }
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=600)
            ) as client:
                async with client.post(
                    endpoint, headers=headers, json=data, allow_redirects=False
                ) as r:
                    if r.status == 200:
                        result = (await r.json())["choices"][0]["message"]["content"]
                        if isinstance(result, str) and result.strip():
                            status, answer = "done", result
        except (
            aiohttp.ClientError,
            TimeoutError,
            KeyError,
            ValueError,
            TypeError,
            IndexError,
        ):
            pass
        finally:
            with db:
                db.execute(
                    "update turns set status=?, answer=? where id=?",
                    (status, answer, uid),
                )

    async def chat(r):
        auth = r.headers.get("Authorization", "").encode()
        if not secrets.compare_digest(auth, ("Bearer " + token).encode()):
            raise web.HTTPForbidden()

        def reply(data, status=200):
            return web.json_response(
                data, status=status, headers={"Cache-Control": "private, no-store"}
            )

        if r.method == "GET":
            rows = db.execute(
                "select id,text,answer,status from turns order by rowid desc limit 60"
            ).fetchall()
            return reply(
                [
                    dict(id=i, text=t, answer=a, status=s)
                    for i, t, a, s in reversed(rows)
                ]
            )
        if r.headers.get("Origin") != origin or r.content_type != "application/json":
            raise web.HTTPForbidden()
        try:
            body = await r.json()
            uid = str(uuid.UUID(str(body["id"])))
            text = body["text"].strip()
            if not 0 < len(text) <= 8000:
                raise ValueError()
        except (ValueError, KeyError, TypeError, AttributeError):
            raise web.HTTPBadRequest()
        old = db.execute("select text from turns where id=?", (uid,)).fetchone()
        if old:
            return reply({}, 202 if old[0] == text else 409)
        last = db.execute(
            "select sid,status from turns order by rowid desc limit 1"
        ).fetchone()
        if last and last[1] == "pending":
            return reply({}, 409)
        sid = last[0] if last else "spaces_" + uuid.uuid4().hex
        with db:
            db.execute(
                "insert into turns values(?,?,NULL,'pending',?)", (uid, text, sid)
            )
        job = asyncio.create_task(finish(uid, text, sid))
        jobs.add(job)
        job.add_done_callback(jobs.discard)
        return reply({}, 202)

    async def close(app):
        for job in list(jobs):
            job.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)
        db.close()

    async def static(r):
        file = r.path[1:] or "index.html"
        if file == "index.html":
            doc = (PUBLIC / file).read_text(encoding="utf8")
            return web.Response(
                text=doc.replace("APP_NAME", html.escape(name)).replace(
                    "THEME_CLASS", theme
                ),
                content_type="text/html",
            )
        if file == "manifest.webmanifest":
            manifest = json.loads((PUBLIC / file).read_text())
            manifest.update(name=name + " Spaces", short_name=name)
            if icon:
                manifest["icons"] = [{"src": "/192.png", "type": "image/png"}]
            return web.json_response(manifest, content_type="application/manifest+json")
        if icon and file.endswith(".png"):
            return web.Response(body=image, content_type="image/png")
        return web.FileResponse(PUBLIC / file)

    @web.middleware
    async def guard(request, handler):
        if request.headers.get("Host") != origin.split("://")[1]:
            raise web.HTTPForbidden()
        resp = await handler(request)
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'"
        )
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    app = web.Application(client_max_size=64000, middlewares=[guard])
    app.on_cleanup.append(close)
    for route in (
        "",
        "index.html",
        "manifest.webmanifest",
        "192.png",
        "512.png",
        "style.css",
        "chat.js",
        "sw.js",
    ):
        app.router.add_get("/" + route, static)
    app.router.add_get("/api/chat", chat, allow_head=False)
    app.router.add_post("/api/chat", chat)
    return app


def serve(home, args):
    os.umask(0o077)
    folder = home / "plugin-data" / "hermes-spaces"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    port = int(os.environ.get("API_SERVER_PORT") or 8642)
    endpoint = f"http://127.0.0.1:{port}/v1/chat/completions"
    origin = args.origin or f"http://127.0.0.1:{args.port}"
    app = create(
        folder / "chat.sqlite",
        os.getenv("SPACES_TOKEN", ""),
        os.getenv("API_SERVER_KEY", ""),
        endpoint,
        origin,
        args.name,
        args.theme,
        args.icon,
    )
    web.run_app(app, host="127.0.0.1", port=args.port, access_log=None)
