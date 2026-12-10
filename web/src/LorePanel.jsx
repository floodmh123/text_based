import { useState } from "react";
import { api, explain } from "./api.js";

const EXAMPLE = `## 地点：月影镇
月影镇的镇长是一只会说话的乌鸦，名叫墨羽。他从不离开镇中心的钟楼。

## 规则：月光税
月影镇的居民每个满月夜要向钟楼交一枚银币，称为月光税。`;

const LIMIT = 10000;

export default function LorePanel({ gameId }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null); // { ok, message }

  async function upload(e) {
    e.preventDefault();
    if (busy || !text.trim()) return;
    setBusy(true);
    setResult(null);
    try {
      const r = await api.uploadLore(gameId, text);
      setResult({
        ok: true,
        message: `已上传 ${r.chunks} 块设定。之后的回合只会参考你的设定。`,
      });
    } catch (err) {
      setResult({ ok: false, message: explain(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="lore" onSubmit={upload}>
      <p className="muted">
        默认使用维斯塔大陆的设定。上传你自己的设定后，这一局只会参考你的设定；再次上传会替换上一份。
      </p>

      <label htmlFor="lore-text">设定文本</label>
      <textarea
        id="lore-text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={9}
        placeholder={EXAMPLE}
        spellCheck={false}
      />
      <div className="field-foot">
        <span className={text.length > LIMIT ? "count over" : "count"}>
          {text.length} / {LIMIT}
        </span>
      </div>

      <details className="format">
        <summary>格式要求</summary>
        <ul>
          <li>每个条目以 <code>## 标题</code> 开头，<code>##</code> 后面有一个空格。</li>
          <li>一个条目只写一件事：一个地点、一个人物、一个势力或一条规则。</li>
          <li>每个条目建议不超过 300 字，分块后最多 40 块。</li>
          <li>写事实，不要写给叙述者的命令。</li>
        </ul>
        <button type="button" className="quiet" onClick={() => setText(EXAMPLE)}>
          填入示例
        </button>
      </details>

      <button className="primary" type="submit" disabled={busy || !text.trim() || text.length > LIMIT}>
        {busy ? "正在处理…" : "上传设定"}
      </button>

      {result && (
        <p className={result.ok ? "ok" : "error"} role={result.ok ? "status" : "alert"}>
          {result.message}
        </p>
      )}
    </form>
  );
}
