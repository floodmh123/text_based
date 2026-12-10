import { useState } from "react";
import { api } from "./api.js";
import { useI18n } from "./i18n.jsx";

const LIMIT = 10000;

export default function LorePanel({ gameId }) {
  const { t, explain } = useI18n();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null); // { ok: true, chunks } 或 { ok: false, err }

  const example = t("lore.example");
  const [ruleA, ruleB] = t("lore.rule1").split("{code}");

  async function upload(e) {
    e.preventDefault();
    if (busy || !text.trim()) return;
    setBusy(true);
    setResult(null);
    try {
      const r = await api.uploadLore(gameId, text);
      setResult({ ok: true, chunks: r.chunks });
    } catch (err) {
      setResult({ ok: false, err });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="lore" onSubmit={upload}>
      <p className="muted">{t("lore.intro")}</p>

      <label htmlFor="lore-text">{t("lore.label")}</label>
      <textarea
        id="lore-text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={9}
        placeholder={example}
        spellCheck={false}
      />
      <div className="field-foot">
        <span className={text.length > LIMIT ? "count over" : "count"}>
          {text.length} / {LIMIT}
        </span>
      </div>

      <details className="format">
        <summary>{t("lore.format")}</summary>
        <ul>
          <li>
            {ruleA}
            <code>{t("lore.codeSample")}</code>
            {ruleB}
          </li>
          <li>{t("lore.rule2")}</li>
          <li>{t("lore.rule3")}</li>
          <li>{t("lore.rule4")}</li>
        </ul>
        <button type="button" className="quiet" onClick={() => setText(example)}>
          {t("lore.fill")}
        </button>
      </details>

      <button className="primary" type="submit" disabled={busy || !text.trim() || text.length > LIMIT}>
        {busy ? t("lore.busy") : t("lore.upload")}
      </button>

      {result && (
        <p className={result.ok ? "ok" : "error"} role={result.ok ? "status" : "alert"}>
          {result.ok ? t("lore.done", { n: result.chunks }) : explain(result.err, "lore")}
        </p>
      )}
    </form>
  );
}
