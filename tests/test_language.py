from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from text_based.config import settings
from text_based.main import app
from text_based.models import LoreChunk
from text_based.rag.ingest import LORE_PATH_EN, chunk_text
from text_based.rag.keyword_search import tokenize
from text_based.rag.retrieval import default_scope


def test_tokenize_english_words_and_chinese_bigrams():
    assert tokenize("The iron mines, 在北方!") == {"iron", "mines", "在北", "北方"}


def test_english_default_lore_has_one_chunk_per_section():
    assert len(chunk_text(LORE_PATH_EN.read_text(encoding="utf-8"))) == 10


def test_long_english_section_is_not_cut_inside_a_word():
    sentence = "The northern mountains hide deep iron mines. "
    chunks = chunk_text("## Mines\n" + sentence * 60)
    assert len(chunks) > 1
    assert all(len(c) <= 900 and c.endswith("mines.") for c in chunks)


def test_language_reaches_the_queue(fake_queue):
    client = TestClient(app, headers={"X-API-Key": settings.api_key.get_secret_value()})
    game_id = client.post("/games", json={"player_name": "E", "setting": "s"}).json()[
        "game_id"
    ]
    r = client.post(f"/games/{game_id}/turns", json={"action": "go", "language": "en"})
    assert r.status_code == 202
    assert fake_queue.calls == [(game_id, 1, "en")]


def test_default_lore_is_filtered_by_language_and_falls_back(fresh_db):
    def contents(session, language):
        stmt = select(LoreChunk.content).where(default_scope(session, language))
        return session.scalars(stmt).all()

    with Session(fresh_db) as session:
        session.add(LoreChunk(content="中", embedding=[0.0] * 1536, source="world.md"))
        session.commit()
        assert contents(session, "en") == ["中"]  # 英文设定还没入库时退回中文
        session.add(
            LoreChunk(content="en", embedding=[0.0] * 1536, source="world.en.md")
        )
        session.commit()
        assert contents(session, "en") == ["en"]
        assert contents(session, "zh") == ["中"]
