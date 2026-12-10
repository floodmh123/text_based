import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import { LangToggle, useI18n } from "./i18n.jsx";
import Narrative from "./Narrative.jsx";
import LorePanel from "./LorePanel.jsx";
import CrownMark from "./CrownMark.jsx";

const MAX_ACTION = 500;
const POLL_MS = 1500;
const STALL_MS = 120000; // 超过两分钟还没写完，不再轮询

export default function Game({ id, onBack }) {
  const { lang, t, explain } = useI18n();
  const [game, setGame] = useState(null);
  const [loadError, setLoadError] = useState(null); // 存错误本身，切换语言时文字跟着变
  const [action, setAction] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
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
    load().catch((e) => setLoadError(e));
  }, [load]);

  const turns = game?.turns ?? [];
  const last = turns[turns.length - 1];
  const pending = last?.status === "pending";

  // 最后一回合还在写时，每隔一会儿问一次
  useEffect(() => {
    if (!pending) return;
    setStalled(false);
    const started = Date.now();
    const timer = setInterval(async () => {
      try {
        const g = await load();
        const l = g.turns[g.turns.length - 1];
        if (l && l.status !== "pending") {
          if (l.status === "done") setFresh(l.turn_number);
          clearInterval(timer);
        } else if (Date.now() - started > STALL_MS) {
          setStalled(true);
          clearInterval(timer);
        }
      } catch {
        /* 网络偶尔失败，下一轮再试 */
      }
    }, POLL_MS);
    return () => clearInterval(timer);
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
    setError(null);
    try {
      await api.submitTurn(id, a, lang);
      setAction("");
      await load();
    } catch (err) {
      setError(err);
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
        <button className="quiet back" onClick={onBack}>{t("game.back")}</button>
        <p className="error" role="alert">{explain(loadError, "load")}</p>
      </main>
    );
  }
  if (!game) {
    return (
      <main className="shell">
        <p className="muted">{t("game.loading")}</p>
      </main>
    );
  }

  const title = game.player_name
    ? t("home.adventureOf", { name: game.player_name })
    : t("home.gameN", { n: game.game_id });

  return (
    <div className="game">
      <header className="game-head">
        <div className="shell head-row">
          <button className="quiet back" onClick={onBack}>{t("game.back")}</button>
          <div className="head-title">
            <CrownMark size={22} />
            <h1>{title}</h1>
          </div>
          <div className="head-actions">
            <button
              className="quiet"
              aria-expanded={loreOpen}
              aria-controls="lore-drawer"
              onClick={() => setLoreOpen((v) => !v)}
            >
              {t("game.lore")}
            </button>
            <LangToggle />
          </div>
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

        {turns.length === 0 && <p className="muted empty">{t("game.empty")}</p>}

        <ol className="turns">
          {turns.map((turn) => (
            <li key={turn.turn_number} className="turn">
              <div className="rail" aria-hidden>
                <span className="num">{turn.turn_number}</span>
              </div>
              <div className="body">
                <p className="act">
                  <span className="who">{t("game.you")}</span>
                  {turn.action}
                </p>
                {turn.status === "done" && turn.narrative && (
                  <Narrative text={turn.narrative} animate={fresh === turn.turn_number} />
                )}
                {turn.status === "pending" && (
                  <p className="writing" role="status">
                    {stalled ? t("game.stalled") : t("game.writing")}
                    {!stalled && <span className="caret" aria-hidden />}
                  </p>
                )}
                {turn.status === "failed" && <p className="error">{t("game.failed")}</p>}
              </div>
            </li>
          ))}
        </ol>
        <div ref={endRef} />
      </main>

      <form className="composer" onSubmit={submit}>
        <div className="shell comp-row">
          <div className="comp-field">
            <label htmlFor="action" className="sr-only">{t("game.actionLabel")}</label>
            <textarea
              id="action"
              value={action}
              onChange={(e) => setAction(e.target.value)}
              onKeyDown={onKey}
              maxLength={MAX_ACTION}
              rows={2}
              disabled={pending}
              placeholder={pending ? t("game.actionPhWriting") : t("game.actionPh")}
            />
            <span className="count">
              {action.length} / {MAX_ACTION}　{t("game.submitHint")}
            </span>
          </div>
          <button className="primary" type="submit" disabled={!action.trim() || busy || pending}>
            {t("game.act")}
          </button>
        </div>
        {error && (
          <div className="shell">
            <p className="error" role="alert">{explain(error, "turn")}</p>
          </div>
        )}
      </form>
    </div>
  );
}
