from text_based.rag.ingest import LORE_PATH, LORE_PATH_EN
from text_based.rag.retrieval import search_lore
import sys
from text_based.rag.retrieval import search_lore, search_lore_hybrid

K = 3

EVAL_SET = [
    # (问题, 命中块里必须出现的关键词)
    # --- 行动句式 ---
    ("我要去港口找一艘船", "白鸦港"),  # 5 白鸦港
    ("我想去拜访那位掌管档案的人", "伊莎贝尔"),  # 7 伊莎贝尔（问题里没有名字）
    # --- 问题里带名字 ---
    ("艾德温伯爵现在有多少债务", "艾德温"),  # 6 艾德温·莫尔
    ("阿尔德里克公爵的命令能执行吗", "阿尔德里克"),  # 3 瓦伦公国
    # --- 只有描述，没有名字 ---
    ("谁欠商人同盟的债", ("艾德温", "欠着他们巨额债务")),  # 6
    ("哪个城市不允许领主带军队进入", "议事会"),  # 5 白鸦港
    ("谁掌握着继承权的证明文件", "继承权"),  # 7 伊莎贝尔
    # --- 规则 ---
    ("军队缺粮怎么办", "雇佣兵"),  # 9 战争与补给
    ("商会怎样才能影响一场战争", "停止军需供应"),  # 4 自由商人同盟
    # --- 历史 ---
    ("帝国为什么分裂", "无王之冬"),  # 10
    # --- 英文 / 中英混杂 ---
    ("explore the harbor and find a ship", "白鸦港"),  # 5
    # --- 容易混淆 ---
    ("谁能向商队收税", "商队税"),  # 2 灰烬河谷，不是 6
    ("渡口税抵押给了谁", "渡口税"),  # 6 艾德温·莫尔
    ("七位大领主和公爵是什么关系", "七位大领主"),  # 3 瓦伦公国
    ("白塔修道院有没有军队", "大规模军队"),  # 7 伊莎贝尔
    ("骑士为领主提供什么", "军事服务"),  # 8 土地与效忠
    # --- 新增：问题里带名字 ---
    ("无王之冬那年发生了什么", "无王之冬"),  # 10
    # --- 新增：只有描述，没有名字 ---
    ("农民离开土地太久会怎样", "收成"),  # 9 战争与补给
    ("河谷里种什么庄稼", "小麦"),  # 2 灰烬河谷
    ("港口里都卖些什么货物", "葡萄酒"),  # 5 白鸦港
    # --- 新增：英文 ---
    ("who runs the abbey", "伊莎贝尔"),
]

HELDOUT_SET = [
    ("我雇的佣兵要发不出工资了怎么办", "按时支付报酬"),
    ("草原上的人是怎么生活的", "游牧部族"),
    ("公爵自己手里有多少兵", "常备卫队"),
    ("我想查一份土地契约", "土地契约"),
    ("哪里能买到好马", "东方的马匹"),
    ("那座桥归谁管", "桥梁"),
    ("I need money, who lends it", "贷款"),
    ("北方有什么矿产", "铁矿山脉"),
    ("伯爵能把权力分给别人吗", "授予骑士"),
    ("为什么那年冬天饿死了很多人", "饥荒"),
]


# 英文题：对应 world.en.md。写题时看过文档，所以不能当作严格的留出集
EVAL_SET_EN = [
    ("I want to find a ship at the harbor", "Whiteraven Harbor"),
    ("who keeps the proof of inheritance rights", "inheritance"),
    ("what do I do if my army runs out of food", "Mercenaries"),
    ("how can the merchants influence a war", "military supplies"),
    ("why did the empire break apart", "Kingless Winter"),
    ("who is allowed to tax the caravans", "caravan tax"),
    ("is there anything valuable in the north", "iron mountains"),
    ("who controls that bridge", "bridge"),
    ("where can I buy a good horse", "eastern horses"),
    ("can a count hand some of his power to others", "knights"),
]


def first_hit_rank(hits, keyword):
    """返回第一个含关键词的块的名次（从 1 开始），没有就返回 None。"""
    keywords = (keyword,) if isinstance(keyword, str) else keyword
    for rank, (content, _dist) in enumerate(hits, start=1):
        heading = content.split("\n", 1)[0]
        print(f"      {rank}. {_dist:.3f}  {heading}")
        if any(k in content for k in keywords):
            return rank
    return None


def main():
    search = search_lore_hybrid if "--hybrid" in sys.argv else search_lore
    print("模式:", "hybrid" if "--hybrid" in sys.argv else "vector")
    eval_set = HELDOUT_SET if "--heldout" in sys.argv else EVAL_SET
    language, lore_path = "zh", LORE_PATH
    if "--en" in sys.argv:
        language, lore_path, eval_set = "en", LORE_PATH_EN, EVAL_SET_EN
    print("数据集:", "heldout" if "--heldout" in sys.argv else "eval")
    # 先自检：关键词必须真的在文档里，否则是评估集写错了，不是检索错了
    text = lore_path.read_text(encoding="utf-8")
    for question, keyword in eval_set:
        keywords = (keyword,) if isinstance(keyword, str) else keyword
        for k in keywords:
            assert k in text, f"关键词 {k!r} 不在文档里（问题：{question}）"

    hit1 = 0
    hit3 = 0
    for question, keyword in eval_set:
        hits = search(question, k=K, language=language)
        rank = first_hit_rank(hits, keyword)

        top_content, top_dist = hits[0]
        shown = rank if rank is not None else "miss"
        line = f"{shown!s:>4} | {top_dist:.3f} | {question}"
        if rank is None:  # 没命中：顺便看看第 1 名拿回来的是什么
            line += f"   -> 第1名: {top_content[:20]!r}"
        print(line)

        if rank is not None:
            hit3 += 1
            if rank == 1:
                hit1 += 1

    n = len(eval_set)
    print(f"\nhit@1 = {hit1}/{n}")
    print(f"hit@{K} = {hit3}/{n}")


if __name__ == "__main__":
    main()
    # TODO 12: 命令行有 --hybrid 就用 search_lore_hybrid，否则用 search_lore
#   提示："--hybrid" in sys.argv
#   然后把 main 里的 search_lore(...) 换成这个变量
