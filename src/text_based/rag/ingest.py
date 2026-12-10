import re
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from text_based.db import engine
from text_based.models import LoreChunk
from text_based.rag.embeddings import embed

# 项目根目录 = 本文件往上数四层（ingest.py -> rag -> text_based -> src -> 根）。
# 这样无论在哪个目录运行（本机或 Docker），都能找到 data/lore/world.md
PROJECT_ROOT = Path(__file__).resolve().parents[3]
LORE_PATH = PROJECT_ROOT / "data" / "lore" / "world.md"
LORE_PATH_EN = LORE_PATH.with_name("world.en.md")
MAX_CHARS = 300  # 中文每块上限
MAX_CHARS_EN = 900  # 同样的内容英文要长得多


def is_mostly_english(text: str) -> bool:
    cjk = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
    latin = sum(1 for c in text if c.isascii() and c.isalpha())
    return latin > cjk * 3


def split_long(content: str, limit: int) -> list[str]:
    """把过长的一节切开。中文按字数切；英文尽量在句子之间切，实在不行在单词之间切。"""
    if not is_mostly_english(content):
        return [content[i : i + limit] for i in range(0, len(content), limit)]
    pieces, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", content):
        units = [sentence] if len(sentence) <= limit else sentence.split()
        # 单个"单词"就超长（比如一长串网址）时只能硬切
        units = [u[i : i + limit] for u in units for i in range(0, len(u), limit)]
        for unit in units:
            if current and len(current) + 1 + len(unit) > limit:
                pieces.append(current)
                current = ""
            current = f"{current} {unit}" if current else unit
    if current:
        pieces.append(current)
    return pieces


def chunk_text(text: str, max_chars: int | None = None) -> list[str]:
    if max_chars is None:
        max_chars = MAX_CHARS_EN if is_mostly_english(text) else MAX_CHARS
    paragraphs = re.split(r"(?m)^(?=## )", text)
    if not re.search(r"(?m)^## ", text):
        raise ValueError("暂不支持没有 '## ' 标题的文本")
    blocks = []
    temp_block = ""
    for par in paragraphs:
        par = par.strip()
        if not par:
            continue
        split_pars = par.split("\n", 1)
        title = split_pars[0].strip()
        if len(split_pars) == 1 and title.startswith("#"):
            continue
        content = (
            split_pars[1].strip() if len(split_pars) > 1 else split_pars[0].strip()
        )
        if len(par) <= max_chars:
            temp_block += title + "\n"
            for i in range(1, len(split_pars)):
                temp_block += split_pars[i]
            blocks.append(temp_block)
            temp_block = ""
        else:
            pieces = split_long(content, max_chars - len(title) - 1)
            for p in pieces:
                temp_block += title + "\n"
                temp_block += p
                blocks.append(temp_block)
                temp_block = ""
    return blocks


def ingest(path: Path) -> None:
    # TODO 2: 读文件（encoding="utf-8"）
    text = path.read_text(encoding="utf-8")
    source = path.name
    # TODO 3: 调 chunk_text 得到块列表
    blocks = chunk_text(text)
    if not blocks:
        print("文件是空的，没有入库")  # 写一句提示，比如"文件是空的，没有入库"
        return
    # TODO 4: 一次调用 embed(块列表) 得到向量列表
    #         加一个检查：向量个数必须等于块个数（不等就说明哪里错了，抛异常，别悄悄继续）
    vectors = embed(blocks)
    if len(vectors) != len(blocks):
        raise RuntimeError("The length of blocks and vectors are not equal")
    # TODO 5: with Session(engine) as session:
    #           TODO 6: 先删掉 source 和这次相同的旧行（source 用 path.name）
    #           为每个 (块, 向量) 建一个 LoreChunk(content=..., embedding=..., source=...)
    #           add_all，commit
    with Session(engine) as session:
        stmt = delete(LoreChunk).where(LoreChunk.source == source)
        session.execute(stmt)
        for block, vec in zip(blocks, vectors):
            session.add(LoreChunk(content=block, embedding=vec, source=source))
        session.commit()
    # TODO 7: 打印"入库 N 块"
    print(f"入库{len(blocks)}块")


def ingest_text(
    text: str, source: str, game_id: int | None, max_chunks: int | None = None
) -> int:
    blocks = chunk_text(text)
    if not blocks:
        raise ValueError("there is no(empty) text to chunk!")
    if not max_chunks is None and len(blocks) > max_chunks:
        raise ValueError(
            f"The text is splitted into {len(blocks)}, exceeding the max length of {max_chunks}"
        )
    vectors = embed(blocks)
    if len(vectors) != len(blocks):
        raise RuntimeError("The length of blocks and vectors are not equal")
    with Session(engine) as session:
        if not game_id is None:
            stmt = delete(LoreChunk).where(LoreChunk.game_id == game_id)
            session.execute(stmt)
        else:
            stmt = delete(LoreChunk).where(
                LoreChunk.game_id.is_(None), LoreChunk.source == source
            )
            session.execute(stmt)

        for block, vec in zip(blocks, vectors):
            session.add(
                LoreChunk(content=block, embedding=vec, source=source, game_id=game_id)
            )
        session.commit()

    return len(blocks)


if __name__ == "__main__":
    ingest(LORE_PATH)
    ingest(LORE_PATH_EN)
