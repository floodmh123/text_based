from sqlalchemy import select
from sqlalchemy.orm import Session

from text_based.db import engine
from text_based.models import LoreChunk
from text_based.rag.embeddings import embed
from text_based.rag.keyword_search import keyword_rank

# 内置设定按语言分成两份，用 source（文件名）区分
DEFAULT_SOURCES = {"zh": "world.md", "en": "world.en.md"}


def default_scope(session: Session, language: str):
    """内置设定的过滤条件。英文设定还没入库时退回中文，避免检索结果为空。"""
    source = DEFAULT_SOURCES.get(language, DEFAULT_SOURCES["zh"])
    stmt = select(LoreChunk.id).where(
        LoreChunk.game_id.is_(None), LoreChunk.source == source
    )
    if session.execute(stmt.limit(1)).first() is None:
        source = DEFAULT_SOURCES["zh"]
    return LoreChunk.game_id.is_(None) & (LoreChunk.source == source)


def search_lore(
    query: str, k: int = 3, *, language: str = "zh"
) -> list[tuple[str, float]]:
    _vector = embed([query])[0]
    dist = LoreChunk.embedding.cosine_distance(_vector)
    with Session(engine) as session:
        stmt = select(LoreChunk, dist.label("dist"))
        stmt = stmt.where(default_scope(session, language)).order_by(dist).limit(k)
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


if __name__ == "__main__":
    for q in ["我想去港口找一艘船", "修道院的院长是谁", "军队缺粮食怎么办"]:
        print(q)
        for content, dist in search_lore(q):
            print(f"  {dist:.3f}  {content[:30]!r}")


def resolve_scope(session: Session, game_id: int | None) -> int | None:
    if game_id is None:
        return None
    stmt = select(LoreChunk.id).where(LoreChunk.game_id == game_id).limit(1)
    if session.execute(stmt).first() is None:
        return None
    else:
        return game_id


def search_lore_hybrid(
    query: str, k: int = 3, *, game_id: int | None = None, language: str = "zh"
):
    with Session(engine) as session:
        scope = resolve_scope(session, game_id)
    # TODO 3: 向量路的查询加 .where(...)：
    #     scope 是 None → LoreChunk.game_id.is_(None)
    #     否则         → LoreChunk.game_id == scope
    #   这个"条件"在向量路和关键词路要一模一样，所以写成一个变量，用两次
    _vector = embed([query])[0]
    dist = LoreChunk.embedding.cosine_distance(_vector)
    stmt = select(LoreChunk, dist.label("dist"))
    if scope is None:
        with Session(engine) as session:
            stmt = stmt.where(default_scope(session, language))
    else:
        stmt = stmt.where(LoreChunk.game_id == scope)
    stmt = stmt.order_by(dist)
    vector_ranking = []
    texts = []
    with Session(engine) as session:
        chunks = session.execute(stmt).all()
        for chunk, _dist in chunks:
            texts.append(chunk.content)
        vector_ranking = list(range(len(texts)))
    key_ranking = keyword_rank(query, texts)
    fused = rrf([vector_ranking, key_ranking])
    result = []
    for _id, _score in fused:
        result.append((texts[_id], _score))
    return result[0:k]
