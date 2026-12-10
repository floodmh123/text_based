import { useEffect, useMemo, useState } from "react";
import { useI18n } from "./i18n.jsx";

// 叙述文字。新写出来的那一回合会像落笔一样逐字出现；历史回合直接显示。
// 点击文字可以跳过动画；系统设置了"减少动态效果"时不播放。
export default function Narrative({ text, animate }) {
  const { t } = useI18n();
  const reduce = useMemo(
    () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false,
    [],
  );
  const run = animate && !reduce;
  const [n, setN] = useState(run ? 0 : text.length);

  useEffect(() => {
    if (!run) {
      setN(text.length);
      return;
    }
    setN(0);
    const t = setInterval(() => {
      setN((v) => {
        if (v >= text.length) {
          clearInterval(t);
          return v;
        }
        return v + 2;
      });
    }, 28);
    return () => clearInterval(t);
  }, [text, run]);

  const shown = text.slice(0, n);
  const writing = n < text.length;

  return (
    <div
      className="narrative"
      onClick={() => writing && setN(text.length)}
      title={writing ? t("game.showAll") : undefined}
    >
      {shown.split("\n").map((p, i, arr) =>
        p.trim() === "" ? null : (
          <p key={i}>
            {p}
            {writing && i === arr.length - 1 && <span className="caret" aria-hidden />}
          </p>
        ),
      )}
    </div>
  );
}
