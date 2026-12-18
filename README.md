# Hermes Spaces

A community plugin for one person and one Hermes Agent. Run `hermes spaces` to serve an installable chat app from the active profile. Opening it reads history without starting a model turn. The first message starts a conversation; subsequent messages reuse it. Japanese UI. No external frontend host, Cloudflare account or build step required.

## Quick start

1. Run the [Hermes API server](https://hermesagent.com/docs/user-guide/features/api-server) on loopback with `API_SERVER_KEY` set in the active profile. Use the same `API_SERVER_PORT` for both processes (default 8642). Use an isolated profile and port for a different agent.
2. Review the [MIT-licensed source](LICENSE), then install the plugin:

```sh
hermes plugins install kkwelfare/hermes-spaces --enable
```

   From a reviewed checkout instead, copy this directory as `plugins/hermes-spaces` inside a fresh Hermes home, then run `hermes plugins enable hermes-spaces`.
3. Generate a separate 43-character random URL-safe token with a password manager. Save it as `SPACES_TOKEN` in the active profile’s private `.env`. Never paste the Hermes API key into the browser. Start in the foreground:

```sh
hermes spaces --name Hermes --theme night
```

4. Open `http://127.0.0.1:9136/` on the server and enter the Spaces token. For a phone, use a private HTTPS reverse proxy (for example Tailscale Serve), preserving Host, Origin and Authorization. Use a dedicated hostname, serve at `/`, disable caching, and set the exact public origin without a trailing slash:

```sh
hermes spaces --origin https://chat.example.org --port 9136 --theme light
```

   Use Safari → Share → Add to Home Screen → Open as Web App. `--icon` accepts a path to a square PNG. Stop with Ctrl+C. Run only one instance per profile.

## Home templates

`hermes spaces` opens the animated chick home. Tap the chick, switch to conversation history, or use the model picker. `--template classic` keeps the text-only interface. The default UI and sprite live in `templates/default/`; `python sprite.py` regenerates the sprite with Pillow. Both templates use the same local conversation. `--icon` changes the PWA icon, not the character.

- The model picker uses the local authenticated `/api/model/options` endpoint. Only current or authenticated providers are listed. If unavailable, the Hermes default is used. Actual image and model support depends on the upstream. Images are converted to JPEG (up to four per message, 1600 px longest side, request under 12 MiB) and stored with the conversation. Images are sent to the configured model when submitted.
- Optional `--weather LAT LON --area LABEL` sends those coordinates to [Open-Meteo](https://open-meteo.com/) for the forecast (15-minute cache). Use a broad area. No location lookup or weather request by default. Check their terms for your use.
- Optional `--health-file PATH` reads a private UTF-8 JSON object **outside the repository and web root**. Use ISO 8601 `measured_at` and one or more numeric fields: `weight_kg`, `body_fat_percent`, `bmi`. The latest record is displayed only to authenticated clients and is not included in prompts. No health service or file is accessed by default. Only point to your own data. Keep all private settings outside source control.

## Trust boundary

The web shell and branding are not secret. The API requires the Spaces token, kept in browser sessionStorage. Anyone holding it can read the shared conversation and operate the agent with its API permissions. Never share it, never expose the upstream API, and do not use this as a multi-user service. Prefer a private network with an identity gate, TLS and rate limiting. Rotate the token and restart to revoke it. API permissions and costs still apply. No approval cards or offline chat. The UI shows 60 recent exchanges; history also persists in plaintext in `plugin-data/hermes-spaces/chat.sqlite` under the profile until manually removed, separately from Hermes history. An interrupted request may have run; check before retrying.

## 日本語

自分のHermesと会話するための個人用PWAです。起動時に会話は作らず、最初の送信で開始します。初期画面はひよこのいるホームです。ひよこをなでたり、会話履歴に切り替えたりできます。従来のテキスト画面は `hermes spaces --template classic` で起動できます。

1. 使用するプロファイルでHermes APIをローカル限定で起動し、`API_SERVER_KEY` を設定します。上記の方法でプラグインを導入します。
2. APIキーとは別に、パスワード管理アプリで英数字・ハイフン・アンダースコアからなるランダムな43文字を生成し、プロファイルの非公開 `.env` に `SPACES_TOKEN` として保存します。
3. `hermes spaces` を実行し、同じマシンで `http://127.0.0.1:9136/` を開きます。画面には専用トークンのみを入力します。スマホでは上記のように専用ホストのHTTPS経路を用意して `--origin` を指定します。Safariの共有からホーム画面に追加できます。
4. 1プロファイル1プロセス・1人専用です。トークン所有者は履歴の閲覧とエージェントへの依頼ができます。会話はサーバーにも平文で残ります。中断した操作は再送前に結果を確認してください。承認カードには対応していません。画像は送信時にモデルへ渡り、会話とともに保存されます。

### ホームの設定

- モデルは接続先のHermesから取得します。手動で選択しない場合はHermesの既定値を使います。
- 天気は `--weather 緯度 経度 --area 地域名` を指定したときだけ、指定座標をOpen-Meteoに送信します。端末の位置情報は取得しません。
- 健康ボタンは `--health-file` に非公開のJSONファイルを指定し、有効な記録がある場合のみ表示されます。形式は上記の `--health-file` を参照してください。個人データは公開フォルダやリポジトリに入れないでください。

## Local checks

Tested with Hermes Agent 1.0.5 on Linux. Requires aiohttp in the Hermes runtime. From the checkout, with `google-chrome` on PATH and Python with aiohttp:

```sh
hermes plugins validate --json .
python -B verify.py
```

The browser test uses a local echo server, not a model. The two bundled icons are generated from `icons.py` (optional: Pillow).