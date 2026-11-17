from sqlalchemy import select
from sqlalchemy.orm import Session

from text_based.db import engine
from text_based.models import LoreChunk
from text_based.rag.embeddings import embed
from text_based.rag.keyword_search import keyword_rank


def search_lore(query: str, k: int = 3) -> list[tuple[str, float]]:
    _vector = embed([query])[0]
    dist = LoreChunk.embedding.cosine_distance(_vector)
    stmt = select(LoreChunk, dist.label("dist")).order_by(dist).limit(k)
    with Session(engine) as session:
        relevant_chunks = session.execute(stmt).all()
        content_score_pairs = []
        for pairs in relevant_chunks:
            content_score_pairs.append((pairs[0].content, pairs[1]))
        return content_score_pairs


def rrf(rankings: list[list[int]], k: int = 60) -> list[tuple[int, float]]:
    """倒数排名融合。每个排名列表里，第 r 名（从 1 数）给该下标加 1/(k + r) 分。"""
    # TODO 7: scores 字典累加；一路里没出现的下标，那一路就不加分
    #   最后按得分从高到低返回下标列表
    #   提示：enumerate(ranking, start=1)，scores.get(idx, 0)
    scores = {}
    vector_ranking = rankings[0]
    keyword_ranking = rankings[1]
    v_rank = 1
    for v in vector_ranking:
        scores[v] = scores.get(v, 0) + 1 / (k + v_rank)
        v_rank += 1
    k_rank = 1
    for key in keyword_ranking:
        scores[key] = scores.get(key, 0) + 1 / (k + k_rank)
        k_rank += 1
    score_list = []
    for key in scores.keys():
        score_list.append(key)
    score_list = sorted(score_list, key=lambda idx: scores[idx], reverse=True)
    result = []
    for s in score_list:
        result.append((s, scores[s]))
    return result


def search_lore_hybrid(query: str, k: int = 3) -> list[tuple[str, float]]:
    # TODO 9: 向量排名：下标按"与查询向量的余弦距离"从小到大
    #   提示：复用 search_lore 的写法，但不要 limit，
    #         按 dist 排序后得到 id 顺序，再映射成"块列表里的下标"
    _vector = embed([query])[0]
    dist = LoreChunk.embedding.cosine_distance(_vector)
    stmt = select(LoreChunk, dist.label("dist")).order_by(dist)
    vector_ranking = []
    texts = []
    with Session(engine) as session:
        chunks = session.execute(stmt).all()
        for chunk, _dist in chunks:
            texts.append(chunk.content)
        vector_ranking = list(
            range(len(texts))
        )  # 基于texts 的榜单（texts 本身就是按照序列拍好的，所以一样）
    # TODO 10: 关键词排名：keyword_rank(query, 所有块的文字)
    key_ranking = keyword_rank(query, texts)

    # TODO 11: fused = rrf([向量排名, 关键词排名])，取前 k
    #   返回 [(块文字, 融合得分), ...]，和 search_lore 的返回结构保持一致
    #   想想：融合得分怎么拿？rrf 现在只返回下标，要不要让它同时返回分数？
    fused = rrf([vector_ranking, key_ranking])
    result = []
    for _id, _score in fused:
        result.append((texts[_id], _score))
    return result[0:k]


if __name__ == "__main__":
    for q in ["我想去港口找一艘船", "修道院的院长是谁", "军队缺粮食怎么办"]:
        print(q)
        for content, dist in search_lore(q):
            print(f"  {dist:.3f}  {content[:30]!r}")
