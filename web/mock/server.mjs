// 假后端：只用来在没有真实后端时调试网页。按真实后端将要提供的 /play 接口实现。
//   node mock/server.mjs        监听 8787
import http from "node:http";

const PORT = 8787;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const MAX_GAMES = 3;
const MAX_TURNS = 20;
const WRITE_MS = 2500;

let nextId = 1;
const games = []; // { game_id, owner, player_name, setting, turns, lore }

function send(res, status, body) {
  res.writeHead(status, { "Content-Type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(body));
}

const view = (g) => ({
  game_id: g.game_id,
  player_name: g.player_name,
  setting: g.setting,
  turns: g.turns,
});

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, "http://x");
  const owner = req.headers["x-player-id"];
  if (!owner || !UUID.test(owner)) {
    return send(res, 422, { detail: "X-Player-Id 缺失或格式不对" });
  }

  let raw = "";
  for await (const c of req) raw += c;
  let body = {};
  try { body = raw ? JSON.parse(raw) : {}; } catch { return send(res, 422, { detail: [{ msg: "JSON 格式错误" }] }); }

  const mine = games.filter((g) => g.owner === owner);
  const m = url.pathname.match(/^\/play\/games(?:\/(\d+))?(?:\/(turns|lore))?$/);
  if (!m) return send(res, 404, { detail: "Not Found" });
  const [, idStr, sub] = m;

  if (!idStr) {
    if (req.method === "GET") return send(res, 200, mine.map(view));
    if (req.method === "POST") {
      if (!body.player_name || !body.setting) return send(res, 422, { detail: [{ msg: "玩家名和设定不能为空" }] });
      if (mine.length >= MAX_GAMES) return send(res, 429, { detail: `每位玩家最多创建 ${MAX_GAMES} 局游戏。` });
      const g = { game_id: nextId++, owner, player_name: body.player_name, setting: body.setting, turns: [], lore: null };
      games.push(g);
      return send(res, 200, view(g));
    }
  }

  const g = mine.find((x) => x.game_id === Number(idStr));
  if (!g) return send(res, 404, { detail: "Game not found" });

  if (!sub && req.method === "GET") return send(res, 200, view(g));

  if (sub === "turns" && req.method === "POST") {
    const action = body.action;
    if (!action || action.length > 500) return send(res, 422, { detail: [{ msg: "行动需要 1 到 500 个字符" }] });
    if (g.turns.at(-1)?.status === "pending") return send(res, 409, { detail: "previous turn pending" });
    if (g.turns.length >= MAX_TURNS) return send(res, 429, { detail: `每局最多 ${MAX_TURNS} 回合。` });
    const t = { turn_number: g.turns.length + 1, action, narrative: null, status: "pending" };
    g.turns.push(t);
    setTimeout(() => {
      if (action.includes("失败")) { t.status = "failed"; return; }
      const lore = g.lore ? `你想起这里的设定：${g.lore.split("\n")[0].replace(/^#+\s*/, "")}。` : "";
      t.narrative =
        `你决定${action}。四周安静了一瞬，随后一切像是被什么推着继续向前。\n\n${lore}远处传来钟声，一声，又一声，提醒你时间并不站在你这边。`;
      t.status = "done";
    }, WRITE_MS);
    return send(res, 202, t);
  }

  if (sub === "lore" && req.method === "PUT") {
    const text = body.text ?? "";
    if (!text.trim() || text.length > 10000) return send(res, 422, { detail: [{ msg: "设定文本需要 1 到 10000 个字符" }] });
    const chunks = (text.match(/^## /gm) || []).length;
    if (!chunks) return send(res, 422, { detail: "暂不支持没有 '## ' 标题的文本" });
    g.lore = text;
    return send(res, 200, { chunks });
  }

  send(res, 404, { detail: "Not Found" });
});

server.listen(PORT, "127.0.0.1", () => console.log(`mock on :${PORT}`));
