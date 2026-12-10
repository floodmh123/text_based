import { useEffect, useState } from "react";
import { api } from "./api.js";
import { LangToggle, useI18n } from "./i18n.jsx";
import CrownMark from "./CrownMark.jsx";

const excerpt = (s, n = 48) => (s && s.length > n ? s.slice(0, n) + "…" : s || "");

export default function Home({ onOpen }) {
  const { t, explain } = useI18n();
  const [games, setGames] = useState(null); // null = 加载中
  const [listError, setListError] = useState(null); // 存错误本身，切换语言时文字跟着变
  const [name, setName] = useState("");
  const [setting, setSetting] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    api
      .listGames()
      .then((list) => setGames([...list].sort((a, b) => b.game_id - a.game_id)))
      .catch((e) => {
        setGames([]);
        setListError(e);
      });
  }, []);

  async function create(e) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const g = await api.createGame(name.trim(), setting.trim());
      onOpen(g.game_id);
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  }

  const canCreate = name.trim() && setting.trim() && !busy;

  return (
    <>
      <div className="shell topbar">
        <LangToggle />
      </div>
      <main className="shell home">
        <section className="intro">
          <div className="brand">
            <CrownMark size={44} />
            <h1>{t("app.title")}</h1>
          </div>
          <p className="lede">{t("home.lede")}</p>

          <form onSubmit={create} className="create">
            <label htmlFor="pname">{t("home.name")}</label>
            <input
              id="pname"
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={50}
              autoComplete="off"
              placeholder={t("home.namePh")}
            />

            <label htmlFor="setting">{t("home.setting")}</label>
            <textarea
              id="setting"
              value={setting}
              onChange={(e) => setSetting(e.target.value)}
              maxLength={1000}
              rows={4}
              placeholder={t("home.settingPh")}
            />
            <div className="field-foot">
              <span className="count">{setting.length} / 1000</span>
            </div>

            <button className="primary" type="submit" disabled={!canCreate}>
              {busy ? t("home.creating") : t("home.start")}
            </button>
            {error && (
              <p className="error" role="alert">
                {explain(error, "create")}
              </p>
            )}
          </form>
        </section>

        <section className="saved" aria-labelledby="saved-h">
          <h2 id="saved-h">{t("home.continue")}</h2>
          {games === null && <p className="muted">{t("home.loading")}</p>}
          {listError && (
            <p className="error" role="alert">
              {explain(listError, "list")}
            </p>
          )}
          {games && games.length === 0 && !listError && (
            <p className="muted">{t("home.none")}</p>
          )}
          {games && games.length > 0 && (
            <ul className="game-list">
              {games.map((g) => (
                <li key={g.game_id}>
                  <button type="button" onClick={() => onOpen(g.game_id)}>
                    <span className="g-title">
                      {g.player_name
                        ? t("home.adventureOf", { name: g.player_name })
                        : t("home.gameN", { n: g.game_id })}
                    </span>
                    <span className="g-turns">
                      {g.turns?.length
                        ? g.turns.length === 1
                          ? t("home.turns1")
                          : t("home.turns", { n: g.turns.length })
                        : t("home.notStarted")}
                    </span>
                    {g.setting && <span className="g-setting">{excerpt(g.setting)}</span>}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <p className="fineprint">{t("home.fine")}</p>
        </section>
      </main>
    </>
  );
}
