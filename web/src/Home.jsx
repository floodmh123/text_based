import { useEffect, useState } from "react";
import { api, explain } from "./api.js";
import CrownMark from "./CrownMark.jsx";

const excerpt = (s, n = 48) => (s && s.length > n ? s.slice(0, n) + "…" : s || "");

export default function Home({ onOpen }) {
  const [games, setGames] = useState(null); // null = 加载中
  const [listError, setListError] = useState("");
  const [name, setName] = useState("");
  const [setting, setSetting] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .listGames()
      .then((list) => setGames([...list].sort((a, b) => b.game_id - a.game_id)))
      .catch((e) => {
        setGames([]);
        setListError(explain(e));
      });
  }, []);

  async function create(e) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const g = await api.createGame(name.trim(), setting.trim());
      onOpen(g.game_id);
    } catch (err) {
      setError(explain(err));
      setBusy(false);
    }
  }

  const canCreate = name.trim() && setting.trim() && !busy;

  return (
    <main className="shell home">
      <section className="intro">
        <div className="brand">
          <CrownMark size={44} />
          <h1>破碎王冠</h1>
        </div>
        <p className="lede">
          你写下要做什么，叙述者接着写下发生了什么。每一局都从你自己的设定开始，也可以带上你写的整个世界。
        </p>

        <form onSubmit={create} className="create">
          <label htmlFor="pname">玩家名</label>
          <input
            id="pname"
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={50}
            autoComplete="off"
            placeholder="例如：艾琳"
          />

          <label htmlFor="setting">开场设定</label>
          <textarea
            id="setting"
            value={setting}
            onChange={(e) => setSetting(e.target.value)}
            maxLength={1000}
            rows={4}
            placeholder="你是谁，身在哪里，想做什么。"
          />
          <div className="field-foot">
            <span className="count">{setting.length} / 1000</span>
          </div>

          <button className="primary" type="submit" disabled={!canCreate}>
            {busy ? "正在创建…" : "开始冒险"}
          </button>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
        </form>
      </section>

      <section className="saved" aria-labelledby="saved-h">
        <h2 id="saved-h">继续冒险</h2>
        {games === null && <p className="muted">正在读取…</p>}
        {listError && (
          <p className="error" role="alert">
            {listError}
          </p>
        )}
        {games && games.length === 0 && !listError && (
          <p className="muted">还没有冒险。从左边开始第一局。</p>
        )}
        {games && games.length > 0 && (
          <ul className="game-list">
            {games.map((g) => (
              <li key={g.game_id}>
                <button type="button" onClick={() => onOpen(g.game_id)}>
                  <span className="g-title">
                    {g.player_name ? `${g.player_name}的冒险` : `第 ${g.game_id} 局`}
                  </span>
                  <span className="g-turns">
                    {g.turns?.length ? `${g.turns.length} 回合` : "未开始"}
                  </span>
                  {g.setting && <span className="g-setting">{excerpt(g.setting)}</span>}
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="fineprint">
          冒险保存在这台浏览器里。清除浏览器数据后，就找不回之前的冒险了。
        </p>
      </section>
    </main>
  );
}
