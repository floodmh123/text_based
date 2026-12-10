import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { ApiError } from "./api.js";

// 界面语言：默认英文，右上角可以切换成中文。选择记在浏览器里。
// 注意：只有界面文字会切换。叙述者写出来的故事用什么语言，取决于后端。
const KEY = "tb_lang";
const DEFAULT_LANG = "en";

const EXAMPLE_ZH = `## 地点：月影镇
月影镇的镇长是一只会说话的乌鸦，名叫墨羽。他从不离开镇中心的钟楼。

## 规则：月光税
月影镇的居民每个满月夜要向钟楼交一枚银币，称为月光税。`;

const EXAMPLE_EN = `## Place: Moonshadow Town
The mayor of Moonshadow Town is a talking raven named Moult. He never leaves the clock tower in the middle of town.

## Rule: The Moon Tax
Every full-moon night, each resident of Moonshadow Town owes one silver coin to the clock tower. This is called the moon tax.`;

const dict = {
  zh: {
    "app.title": "破碎王冠",
    "lang.switch": "English",
    "lang.label": "切换语言",

    "home.lede":
      "你写下要做什么，叙述者接着写下发生了什么。每一局都从你自己的设定开始，也可以带上你写的整个世界。",
    "home.name": "玩家名",
    "home.namePh": "例如：艾琳",
    "home.setting": "开场设定",
    "home.settingPh": "你是谁，身在哪里，想做什么。",
    "home.creating": "正在创建…",
    "home.start": "开始冒险",
    "home.continue": "继续冒险",
    "home.loading": "正在读取…",
    "home.none": "还没有冒险。从左边开始第一局。",
    "home.adventureOf": "{name}的冒险",
    "home.gameN": "第 {n} 局",
    "home.turns": "{n} 回合",
    "home.turns1": "1 回合",
    "home.notStarted": "未开始",
    "home.fine": "冒险保存在这台浏览器里。清除浏览器数据后，就找不回之前的冒险了。",

    "game.back": "返回",
    "game.lore": "世界设定",
    "game.loading": "正在读取…",
    "game.empty": "故事还没有开始。在下面写下你的第一个行动。",
    "game.you": "你",
    "game.writing": "叙述者正在落笔",
    "game.stalled": "叙述者很久没有回应。稍后刷新页面再看。",
    "game.failed": "这一回合没有写成。直接提交新的行动即可。",
    "game.actionLabel": "你的行动",
    "game.actionPhWriting": "叙述者正在落笔…",
    "game.actionPh": "你要做什么？",
    "game.submitHint": "Ctrl + Enter 提交",
    "game.act": "行动",
    "game.showAll": "点击显示全文",

    "lore.intro":
      "默认使用内置的世界设定。上传你自己的设定后，这一局只会参考你的设定；再次上传会替换上一份。",
    "lore.label": "设定文本",
    "lore.format": "格式要求",
    "lore.codeSample": "## 标题",
    "lore.rule1": "每个条目以 {code} 开头，## 后面有一个空格。",
    "lore.rule2": "一个条目只写一件事：一个地点、一个人物、一个势力或一条规则。",
    "lore.rule3": "每个条目建议不超过 300 字，分块后最多 40 块。",
    "lore.rule4": "写事实，不要写给叙述者的命令。",
    "lore.fill": "填入示例",
    "lore.busy": "正在处理…",
    "lore.upload": "上传设定",
    "lore.done": "已上传 {n} 块设定。之后的回合只会参考你的设定。",
    "lore.example": EXAMPLE_ZH,

    "err.network": "连不上服务器。检查网络后再试。",
    "err.404": "找不到这局游戏。回到列表重新选择。",
    "err.409": "上一回合还在写。等它写完再行动。",
    "err.429": "操作太频繁了，稍后再试。",
    "err.422": "输入不符合要求，检查后再提交。",
    "err.5xx": "服务暂时不可用。稍后再试。",
    "err.other": "出错了（{status}）。稍后再试。",
  },
  en: {
    "app.title": "Broken Crown",
    "lang.switch": "中文",
    "lang.label": "Switch language",

    "home.lede":
      "You write what you do; the narrator writes what happens next. Every game starts from a setting you write, and you can bring a whole world of your own.",
    "home.name": "Player name",
    "home.namePh": "e.g. Elin",
    "home.setting": "Opening setting",
    "home.settingPh": "Who you are, where you are, and what you want to do.",
    "home.creating": "Creating…",
    "home.start": "Start adventure",
    "home.continue": "Continue",
    "home.loading": "Loading…",
    "home.none": "No adventures yet. Start your first one with the form.",
    "home.adventureOf": "{name}’s adventure",
    "home.gameN": "Game {n}",
    "home.turns": "{n} turns",
    "home.turns1": "1 turn",
    "home.notStarted": "Not started",
    "home.fine":
      "Your adventures are saved in this browser. If you clear your browser data, they can’t be recovered.",

    "game.back": "Back",
    "game.lore": "World setting",
    "game.loading": "Loading…",
    "game.empty": "The story hasn’t started. Write your first action below.",
    "game.you": "You",
    "game.writing": "The narrator is writing",
    "game.stalled": "The narrator hasn’t responded in a while. Refresh the page later.",
    "game.failed": "This turn couldn’t be written. Just submit a new action.",
    "game.actionLabel": "Your action",
    "game.actionPhWriting": "The narrator is writing…",
    "game.actionPh": "What do you do?",
    "game.submitHint": "Ctrl + Enter to submit",
    "game.act": "Act",
    "game.showAll": "Click to show all",

    "lore.intro":
      "Games use the built-in world setting by default. Once you upload your own, this game uses only yours; uploading again replaces the previous one.",
    "lore.label": "Setting text",
    "lore.format": "Format requirements",
    "lore.codeSample": "## Title",
    "lore.rule1": "Start each entry with {code}, with a space after ##.",
    "lore.rule2": "One entry, one subject: a place, a character, a faction, or a rule.",
    "lore.rule3": "Keep each entry under about 300 characters; the text is split into at most 40 chunks.",
    "lore.rule4": "Write facts, not instructions to the narrator.",
    "lore.fill": "Insert example",
    "lore.busy": "Processing…",
    "lore.upload": "Upload setting",
    "lore.done": "Uploaded {n} chunk(s) of setting. Later turns will use only your setting.",
    "lore.example": EXAMPLE_EN,

    "err.network": "Can’t reach the server. Check your connection and try again.",
    "err.404": "Can’t find this game. Go back to the list and choose again.",
    "err.409": "The previous turn is still being written. Wait for it to finish before acting.",
    "err.429": "Too many requests. Try again later.",
    "err.429.create": "You’ve reached the maximum number of games per player.",
    "err.429.turn": "You’ve reached the turn limit. Try again later.",
    "err.429.lore": "You’ve uploaded too many times. Try again later.",
    "err.422": "That input isn’t valid. Check it and try again.",
    "err.422.lore":
      "The text doesn’t match the required format. Each entry must start with “## ”, and the text must be 1 to 10,000 characters.",
    "err.5xx": "The service is temporarily unavailable. Try again later.",
    "err.other": "Something went wrong ({status}). Try again later.",
  },
};

const HAS_CJK = /[㐀-鿿]/;

function readStored() {
  try {
    const v = localStorage.getItem(KEY);
    if (v === "zh" || v === "en") return v;
  } catch {
    /* 浏览器不让用 localStorage 时，用默认语言 */
  }
  return DEFAULT_LANG;
}

const Ctx = createContext(null);

export function I18nProvider({ children }) {
  const [lang, setLang] = useState(readStored);

  useEffect(() => {
    document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
    document.title = dict[lang]["app.title"];
    try {
      localStorage.setItem(KEY, lang);
    } catch {
      /* 忽略 */
    }
  }, [lang]);

  const t = useCallback(
    (key, vars) => {
      let s = dict[lang][key] ?? dict.en[key] ?? key;
      if (vars) for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, v);
      return s;
    },
    [lang],
  );

  // 把接口错误翻成玩家看得懂的话。ctx 说明这是哪一步出的错：create / turn / lore。
  // 后端的 detail 是中文：英文界面下遇到中文 detail 就换成对应的英文提示。
  const explain = useCallback(
    (err, ctx) => {
      if (!(err instanceof ApiError) || err.status === 0) return t("err.network");
      const detail = err.detail && !(lang === "en" && HAS_CJK.test(err.detail)) ? err.detail : "";
      const pick = (base) => (ctx && dict[lang][`${base}.${ctx}`] ? t(`${base}.${ctx}`) : t(base));
      switch (err.status) {
        case 404:
          return t("err.404");
        case 409:
          return t("err.409");
        case 429:
          return detail || pick("err.429");
        case 422:
          return detail || pick("err.422");
        case 502:
        case 503:
        case 504:
          return t("err.5xx");
        default:
          return t("err.other", { status: err.status });
      }
    },
    [lang, t],
  );

  const value = useMemo(
    () => ({ lang, t, explain, toggle: () => setLang((l) => (l === "en" ? "zh" : "en")) }),
    [lang, t, explain],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useI18n = () => useContext(Ctx);

export function LangToggle() {
  const { t, toggle } = useI18n();
  return (
    <button type="button" className="quiet lang" onClick={toggle} aria-label={t("lang.label")}>
      {t("lang.switch")}
    </button>
  );
}
