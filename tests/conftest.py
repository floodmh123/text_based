import pytest
from sqlalchemy import create_engine

from text_based.models import Base


# TODO A: reset_state fixture，每个测试前新建一个临时数据库
@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    # TODO 1: 用 tmp_path 造一个临时数据库文件的 engine
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    # TODO 2: 用 Base.metadata.create_all 在它上面建表
    Base.metadata.create_all(engine)
    # TODO 3: 用 monkeypatch 把 main.engine 换成它
    monkeypatch.setattr("text_based.main.engine", engine)
    monkeypatch.setattr("text_based.tasks.engine", engine)
    monkeypatch.setattr("text_based.play.engine", engine)
    monkeypatch.setattr("text_based.service.engine", engine)
    return engine


class FakeTask:
    def __init__(self):
        self.calls = []

    def delay(self, *args):
        # TODO: 记下参数
        self.calls.append(args)


@pytest.fixture(autouse=True)
def fake_queue(monkeypatch):
    fake = FakeTask()
    # TODO: 把 "main.process_turn" 换成 fake
    monkeypatch.setattr("text_based.service.process_turn", fake)
    return fake  # 测试里写 fake_queue 参数就能拿到它


# conftest.py
@pytest.fixture(autouse=True)
def fake_lore(monkeypatch):
    # TODO: 把 "tasks.search_lore" 换成一个永远返回空列表 [] 的函数
    #   参数要和真的一致（query, k=3）
    def fake(query, k=3, game_id=None, language="zh"):
        return []

    monkeypatch.setattr("text_based.tasks.search_lore_hybrid", fake)
