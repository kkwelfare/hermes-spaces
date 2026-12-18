"""One private chat per profile. No browser-supplied upstream URLs or session IDs."""

import asyncio
import base64
import html
import json
import os
import re
import secrets
import sqlite3
import time
import uuid
from pathlib import Path

import aiohttp
from aiohttp import web

PUBLIC = Path(__file__).parent / "public"


def read_health(path):
    if not path:
        return None
    try:
        obj = json.loads(Path(path).read_text(encoding="utf8"))
        stamp = obj["measured_at"]
        from datetime import datetime

        out = {"measured_at": datetime.fromisoformat(stamp).isoformat()}
        for field in ("weight_kg", "body_fat_percent", "bmi"):
            value = obj.get(field)
            if type(value) in (float, int) and 0 <= value < 1000:
                out[field] = value
        return out if len(out) > 1 else None
    except (OSError, ValueError, TypeError, KeyError):
        return None


def attachments(images):
    if not isinstance(images, list) or len(images) > 4:
        raise ValueError()
    for item in images:
        if not isinstance(item, str) or not item.startswith("data:image/jpeg;base64,"):
            raise ValueError()
        raw = base64.b64decode(item.split(",", 1)[1], validate=True)
        if not raw.startswith(bytes.fromhex("ffd8ff")) or not raw.endswith(
            bytes.fromhex("ffd9")
        ):
            raise ValueError()
    return images


def create(
    path,
    token,
    api_key,
    endpoint,
    origin,
    name="Hermes",
    theme="night",
    icon=None,
    template="default",
    weather=None,
    area="地域",
    health=None,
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
    folder = (
        PUBLIC.parent / "templates" / "default" if template == "default" else PUBLIC
    )
    if weather and not (-90 <= weather[0] <= 90 and -180 <= weather[1] <= 180):
        raise ValueError("Invalid coordinates")
    if icon:
        image = Path(icon).read_bytes()
        if not image.startswith(bytes.fromhex("89504e470d0a1a0a")):
            raise ValueError("Expected PNG")
    db = sqlite3.connect(path)
    db.execute(
        "create table if not exists turns(id text primary key, text text, answer text, status text, sid text)"
    )
    with db:
        columns = {row[1] for row in db.execute("pragma table_info(turns)")}
        if "images" not in columns:
            db.execute("alter table turns add column images text default '[]'")
        if "model" not in columns:
            db.execute("alter table turns add column model text default 'default'")
        db.execute("update turns set status='unknown' where status='pending'")
    jobs = set()

    model_map = {"default": (None, "hermes-agent")}
    weather_cache = {"data": None, "ts": 0}

    async def get_models():
        result = [dict(id="default", label="既定（自動）", short="自動")]
        fresh = {"default": (None, "hermes-agent")}
        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=6)
            ) as client:
                url = endpoint.split("/v1/chat/completions")[0] + "/api/model/options"
                async with client.get(
                    url,
                    headers={"Authorization": "Bearer " + api_key},
                    allow_redirects=False,
                ) as resp:
                    resp.raise_for_status()
                    data = await resp.json()
            for provider in data["providers"]:
                if not provider.get("authenticated") and not provider.get("is_current"):
                    continue
                slug = provider["slug"]
                for model in provider["models"]:
                    if (
                        not isinstance(model, str)
                        or not model
                        or model in (provider.get("unavailable_models") or [])
                    ):
                        continue
                    key = slug + ":" + model
                    fresh[key] = (slug, model)
                    result.append(
                        dict(id=key, label=model, short=model.split("/")[-1], note=slug)
                    )
            model_map.clear()
            model_map.update(fresh)
        except (
            aiohttp.ClientError,
            TimeoutError,
            KeyError,
            ValueError,
            TypeError,
            AttributeError,
        ):
            pass
        return result

    async def get_weather():
        if not weather:
            return None
        now = time.monotonic()
        if now - weather_cache["ts"] < 900 and weather_cache["data"]:
            return weather_cache["data"]
        lat, lon = weather
        params = dict(
            latitude=lat,
            longitude=lon,
            timezone="auto",
            forecast_days=2,
            current="temperature_2m,weather_code,relative_humidity_2m,wind_speed_10m",
            daily="weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        )
        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=6)
            ) as client:
                async with client.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params=params,
                    allow_redirects=False,
                ) as resp:
                    resp.raise_for_status()
                    data = await resp.json()
            cur = data["current"]
            daily = data["daily"]
            days = [
                dict(
                    code=daily["weather_code"][i],
                    max=daily["temperature_2m_max"][i],
                    min=daily["temperature_2m_min"][i],
                    pop=daily["precipitation_probability_max"][i],
                )
                for i in range(2)
            ]
            weather_cache.update(
                ts=now,
                data=dict(
                    area=area,
                    temp=cur["temperature_2m"],
                    code=cur["weather_code"],
                    humidity=cur["relative_humidity_2m"],
                    wind=cur["wind_speed_10m"],
                    days=days,
                ),
            )
        except (
            aiohttp.ClientError,
            TimeoutError,
            KeyError,
            ValueError,
            TypeError,
            IndexError,
        ):
            pass
        return weather_cache["data"]

    async def finish(uid, text, sid, images, spec):
        status, answer = "unknown", None
        try:
            headers = {
                "Authorization": "Bearer " + api_key,
                "X-Hermes-Session-Id": sid,
                "Idempotency-Key": uid,
            }
            provider, model = spec
            content = text
            if images:
                content = [{"type": "text", "text": text}] if text else []
                content.extend(
                    {"type": "image_url", "image_url": {"url": src}} for src in images
                )
            data = {
                "model": model,
                "stream": False,
                "messages": [{"role": "user", "content": content}],
            }
            if provider:
                data["provider"] = provider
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

        if r.path == "/api/home":
            models, forecast = await asyncio.gather(get_models(), get_weather())
            return reply(
                dict(models=models, weather=forecast, health=read_health(health))
            )
        if r.method == "GET":
            rows = db.execute(
                "select id,text,answer,status,images from turns order by rowid desc limit 60"
            ).fetchall()
            return reply(
                [
                    dict(id=i, text=t, answer=a, status=s, images=json.loads(imgs))
                    for i, t, a, s, imgs in reversed(rows)
                ]
            )
        if r.headers.get("Origin") != origin or r.content_type != "application/json":
            raise web.HTTPForbidden()
        try:
            body = await r.json()
            uid = str(uuid.UUID(str(body["id"])))
            text = body["text"].strip()
            images = attachments(body.get("images", []))
            encoded = json.dumps(images)
            model = body.get("model", "default")
            if model not in model_map or (not text and not images) or len(text) > 8000:
                raise ValueError()
        except (ValueError, KeyError, TypeError, AttributeError):
            raise web.HTTPBadRequest()
        old = db.execute(
            "select text,images,model from turns where id=?", (uid,)
        ).fetchone()
        if old:
            return reply({}, 202 if old == (text, encoded, model) else 409)
        last = db.execute(
            "select sid,status from turns order by rowid desc limit 1"
        ).fetchone()
        if last and last[1] == "pending":
            return reply({}, 409)
        sid = last[0] if last else "spaces_" + uuid.uuid4().hex
        with db:
            db.execute(
                "insert into turns(id,text,status,sid,images,model) values(?,?,'pending',?,?,?)",
                (uid, text, sid, encoded, model),
            )
        job = asyncio.create_task(finish(uid, text, sid, images, model_map[model]))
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
            doc = (folder / file).read_text(encoding="utf8")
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
        if file in ("chick-sheet.png", "style.css", "chat.js"):
            return web.FileResponse(folder / file)
        if icon and file.endswith(".png"):
            return web.Response(body=image, content_type="image/png")
        return web.FileResponse(PUBLIC / file)

    @web.middleware
    async def guard(request, handler):
        if request.headers.get("Host") != origin.split("://")[1]:
            raise web.HTTPForbidden()
        resp = await handler(request)
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'"
        )
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    app = web.Application(client_max_size=12 * 1024 * 1024, middlewares=[guard])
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
    if template == "default":
        app.router.add_get("/chick-sheet.png", static)
    app.router.add_get("/api/home", chat, allow_head=False)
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
        args.template,
        args.weather,
        args.area,
        args.health_file,
    )
    web.run_app(app, host="127.0.0.1", port=args.port, access_log=None)
