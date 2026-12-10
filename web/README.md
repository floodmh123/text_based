# 破碎王冠 · 网页

React + Vite。浏览器只访问同一个域名下的 `/api/...`，由 Caddy（线上）或 Vite（开发）转发到后端的 `/play/...`。

## 本地开发

```powershell
npm install

# 方式一：假后端（没有真后端时用，按下面的接口约定实现）
node mock/server.mjs        # 另开一个终端
npm run dev

# 方式二：连本地真实后端（后端实现了 /play 之后）
$env:API_KEY = "你的本地密钥"
$env:VITE_API_TARGET = "http://127.0.0.1:8000"
npm run dev
```

打开 http://127.0.0.1:5173 。

## 玩家接口约定（后端要实现的 /play）

所有请求带请求头 `X-Player-Id`（浏览器生成的 UUID，存在 localStorage）。缺失或不是 UUID 返回 422。
玩家只能看到和操作自己的游戏，别人的游戏一律返回 404（不要返回 403，否则等于告诉对方这局存在）。

| 方法和路径 | 请求体 | 成功返回 | 失败情况 |
|---|---|---|---|
| `GET /play/games` | | 自己的游戏列表，每项 `{game_id, player_name, setting, turns}` | |
| `POST /play/games` | `{player_name, setting}` | 200，`{game_id, player_name, setting, turns: []}` | 429：游戏数达上限 |
| `GET /play/games/{id}` | | `{game_id, player_name, setting, turns: [{turn_number, action, narrative, status}]}` | 404 |
| `POST /play/games/{id}/turns` | `{action}` | 202，回合对象，`status: "pending"` | 404；409 上一回合未完成；422；429 回合数或当日总量达上限；503 队列不可用 |
| `PUT /play/games/{id}/lore` | `{text}` | `{chunks: N}` | 404；422；429；502 |

注意：

- `GET` 的游戏对象里必须有 `player_name` 和 `setting`，页面要用。
- 429 的 `detail` 要写成给玩家看的中文，页面会直接显示它，例如 `每位玩家最多创建 3 局游戏。`
- 422 的 `detail` 可以是字符串，也可以是 FastAPI 默认的校验错误列表，页面两种都能显示。

## 上线

1. 把 `Caddyfile.new` 的内容替换项目根目录的 `Caddyfile`。
2. `docker-compose.prod.yml` 里 `caddy` 服务：去掉 `image: caddy:2`，换成 `build: ./web`，并加上 `environment: { API_KEY: ${API_KEY} }`。
3. 项目根目录的 `.dockerignore` 加一行 `web`，免得后端镜像把前端的东西也打进去。
4. 推送后 CI/CD 会自动重建（`docker compose up -d --build` 会先用 Node 打包网页）。

## 界面语言 / Language

界面默认英文，右上角的按钮可以切换中文，选择记在浏览器里（`localStorage` 的 `tb_lang`）。所有界面文字都在 `src/i18n.jsx` 的 `dict` 里，新增文字时两种语言各加一条。

只有界面文字会切换。叙述者写出来的故事用什么语言，由后端的提示词和设定文本决定。后端返回的错误 `detail` 是中文，英文界面下会自动换成英文提示（见 `i18n.jsx` 的 `explain`）。
