// 和后端 /play 接口通信。浏览器只认 /api，Caddy（线上）或 Vite（开发）负责转发。

const BASE = "/api";
const ID_KEY = "tb_player_id";

let memoryId = null; // 浏览器不让用 localStorage 时的后备

// 玩家身份：第一次访问时在浏览器里生成一个随机 UUID，之后一直用它。
// 谁拿着这个 UUID，谁就是这个玩家，所以它不会显示在页面上。
export function playerId() {
  try {
    let id = localStorage.getItem(ID_KEY);
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem(ID_KEY, id);
    }
    return id;
  } catch {
    memoryId ??= crypto.randomUUID();
    return memoryId;
  }
}

export class ApiError extends Error {
  constructor(status, detail) {
    super(detail || `HTTP ${status}`);
    this.status = status;
    this.detail = detail;
  }
}

// FastAPI 的 detail 可能是字符串，也可能是校验错误的列表
function readDetail(body) {
  const d = body?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => x?.msg).filter(Boolean).join("；");
  return "";
}

async function request(method, path, body) {
  let res;
  try {
    res = await fetch(BASE + path, {
      method,
      headers: {
        "X-Player-Id": playerId(),
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "");
  }
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* 没有 JSON 内容 */
  }
  if (!res.ok) throw new ApiError(res.status, readDetail(data));
  return data;
}

export const api = {
  listGames: () => request("GET", "/games"),
  createGame: (player_name, setting) =>
    request("POST", "/games", { player_name, setting }),
  getGame: (id) => request("GET", `/games/${id}`),
  submitTurn: (id, action, language) =>
    request("POST", `/games/${id}/turns`, { action, language }),
  uploadLore: (id, text) => request("PUT", `/games/${id}/lore`, { text }),
};
