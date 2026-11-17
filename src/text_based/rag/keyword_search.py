def tokenize(text: str) -> set[str]:
    """把文字切成相邻两个字符的片段集合（字符二元组）。
    "继承权的证明" → {"继承", "承权", "权的", "的证", "证明"}
    """
    # TODO 1: 去掉所有不是字母/数字/汉字的字符（空白、标点）
    #   提示：用 isalnum() 过滤，再拼回字符串
    # TODO 2: 返回集合：每个位置 i 取 text[i:i+2]
    #   注意：长度不足 2 时 range 为空，返回空集合，没问题
    pure_words = ""
    for char in text:
        if char.isalnum():
            pure_words += char
    tokens = set()
    for i in range(0, len(pure_words) - 1):
        tokens.add(pure_words[i : i + 2])
    return tokens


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
