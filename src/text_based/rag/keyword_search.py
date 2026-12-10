import re

# 英文里几乎每段都有的词，对区分内容没有帮助
STOPWORDS = frozenset(
    "a an and are as at be but by can do does for from has have how i if in into is it its "
    "me my of on or so that the their them there they this to was we what when where which "
    "who whom why will with would you your".split()
)


def tokenize(text: str) -> set[str]:
    """英文按单词切（去掉常见词），中文切成相邻两个字的片段，两种可以混在一起。
    "The iron mines 在北方" → {"iron", "mines", "在北", "北方"}
    """
    words = set(re.findall(r"[a-z0-9]+", text.lower())) - STOPWORDS
    cjk = "".join(c for c in text if c.isalnum() and not c.isascii())
    return words | {cjk[i : i + 2] for i in range(len(cjk) - 1)}


def keyword_rank(query: str, chunks: list[str]) -> list[int]:
    """返回 chunks 的下标，按关键词得分从高到低；得分为 0 的不返回。"""
    # TODO 3: q = tokenize(query)；每个块各自的 tokenize 结果，存成列表
    q = tokenize(query)
    l = []
    for chunk in chunks:
        l.append(tokenize(chunk))
    # TODO 4: df 字典：df[g] = 含有二元组 g 的块有几个（只统计 q 里出现的 g）
    #   提示：for g in q: df[g] = sum(1 for 块 in 各块的集合 if g in 块)
    df: dict = {}
    for g in q:
        df[g] = sum(1 for block in l if g in block)
    # TODO 5: 每个块的得分 = sum(1 / df[g] for g in q 且 g 在这个块里)
    #   一个二元组只在 1 块里 → 贡献 1；在 8 块里 → 只贡献 1/8
    #   注意：q 里有的二元组可能在所有块里都没出现（df 为 0），要跳过，别除以 0
    score_list = []
    cur_id = 0
    for chunk in chunks:
        score = sum(1 / df[g] for g in q if g in l[cur_id])
        score_list.append((cur_id, score))
        cur_id += 1
    # TODO 6: 得分 > 0 的块，按得分从高到低排下标，返回
    #   提示：先造 [(下标, 得分), ...]，再 sorted(..., key=lambda x: x[1], reverse=True)
    pairs = [(i, s) for i, s in score_list if s > 0]
    ranked = sorted(pairs, key=lambda x: x[1], reverse=True)
    return [i for i, s in ranked]
