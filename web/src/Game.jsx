import { useCallback, useEffect, useRef, useState } from "react";
import { api, explain } from "./api.js";
import Narrative from "./Narrative.jsx";
import LorePanel from "./LorePanel.jsx";
import CrownMark from "./CrownMark.jsx";

const MAX_ACTION = 500;
const POLL_MS = 1500;
const STALL_MS = 120000; // 超过两分钟还没写完，不再轮询

export default function Game({ id, onBack }) {
  const [game, setGame] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [action, setAction] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [fresh, setFresh] = useState(null); // 刚写完、需要播放落笔动画的回合号
  const [stalled, setStalled] = useState(false);
  const [loreOpen, setLoreOpen] = useState(false);
  const endRef = useRef(null);

  const load = useCallback(async () => {
    const g = await api.getGame(id);
    setGame(g);
    return g;
  }, [id]);

  useEffect(() => {
    load().catch((e) => setLoadError(explain(e)));
  }, [load]);

  const turns = game?.turns ?? [];
  const last = turns[turns.length - 1];
  const pending = last?.status === "pending";

  // 最后一回合还在写时，每隔一会儿问一次
  useEffect(() => {
    if (!pending) return;
    setStalled(false);
    const started = Date.now();
    const t = setInterval(async () => {
      try {
        const g = await load();
        const l = g.turns[g.turns.length - 1];
        if (l && l.status !== "pending") {
          if (l.status === "done") setFresh(l.turn_number);
          clearInterval(t);
        } else if (Date.now() - started > STALL_MS) {
          setStalled(true);
          clearInterval(t);
        }
      } catch {
        /* 网络偶尔失败，下一轮再试 */
      }
    }, POLL_MS);
    return () => clearInterval(t);
  }, [pending, load]);

  // 新内容出现时滚到底部
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [turns.length, pending, fresh]);

  async function submit(e) {
    e?.preventDefault();
    const a = action.trim();
    if (!a || busy || pending) return;
    setBusy(true);
    setError("");
    try {
      await api.submitTurn(id, a);
      setAction("");
      await load();
    } catch (err) {
      setError(explain(err));
      if (err.status === 409) load().catch(() => {});
    } finally {
      setBusy(false);
    }
  }

  function onKey(e) {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) submit(e);
  }

  if (loadError) {
    return (
      <main className="shell">
        <button className="quiet back" onClick={onBack}>返回</button>
        <p className="error" role="alert">{loadError}</p>
      </main>
    );
  }
  if (!game) {
    return (
      <main className="shell">
        <p className="muted">正在读取…</p>
      </main>
    );
  }

  const title = game.player_name ? `${game.player_name}的冒险` : `第 ${game.game_id} 局`;

  return (
    <div className="game">
      <header className="game-head">
        <div className="shell head-row">
          <button className="quiet back" onClick={onBack}>返回</button>
          <div className="head-title">
            <CrownMark size={22} />
            <h1>{title}</h1>
          </div>
          <button
            className="quiet"
            aria-expanded={loreOpen}
            aria-controls="lore-drawer"
            onClick={() => setLoreOpen((v) => !v)}
          >
            世界设定
          </button>
        </div>
      </header>

      {loreOpen && (
        <section className="lore-drawer" id="lore-drawer">
          <div className="shell">
            <LorePanel gameId={game.game_id} />
          </div>
        </section>
      )}

      <main className="shell chronicle">
        {game.setting && <p className="setting">{game.setting}</p>}

        {turns.length === 0 && (
          <p className="muted empty">
            故事还没有开始。在下面写下你的第一个行动。
          </p>
        )}

        <ol className="turns">
          {turns.map((t) => (
            <li key={t.turn_number} className="turn">
              <div className="rail" aria-hidden>
                <span className="num">{t.turn_number}</span>
              </div>
              <div className="body">
                <p className="act">
                  <span className="who">你</span>
                  {t.action}
                </p>
                {t.status === "done" && t.narrative && (
                  <Narrative text={t.narrative} animate={fresh === t.turn_number} />
                )}
                {t.status === "pending" && (
                  <p className="writing" role="status">
                    {stalled
                      ? "叙述者很久没有回应。稍后刷新页面再看。"
                      : "叙述者正在落笔"}
                    {!stalled && <span className="caret" aria-hidden />}
                  </p>
                )}
                {t.status === "failed" && (
                  <p className="error">这一回合没有写成。直接提交新的行动即可。</p>
                )}
              </div>
            </li>
          ))}
        </ol>
        <div ref={endRef} />
      </main>

      <form className="composer" onSubmit={submit}>
        <div className="shell comp-row">
          <div className="comp-field">
            <label htmlFor="action" className="sr-only">你的行动</label>
            <textarea
              id="action"
              value={action}
              onChange={(e) => setAction(e.target.value)}
              onKeyDown={onKey}
              maxLength={MAX_ACTION}
              rows={2}
              disabled={pending}
              placeholder={pending ? "叙述者正在落笔…" : "你要做什么？"}
            />
            <span className="count">
              {action.length} / {MAX_ACTION}　Ctrl + Enter 提交
            </span>
          </div>
          <button className="primary" type="submit" disabled={!action.trim() || busy || pending}>
            行动
          </button>
        </div>
        {error && (
          <div className="shell">
            <p className="error" role="alert">{error}</p>
          </div>
        )}
      </form>
    </div>
  );
}
