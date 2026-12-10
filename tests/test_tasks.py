import pytest
from sqlalchemy.orm import Session
from sqlalchemy import select

from text_based.models import Game, Turn
from text_based.tasks import process_turn


def test_process_turn_success(fresh_db, monkeypatch):
    # TODO 1: 准备一个 history 记录用的列表，写一个假的 play_turn
    #         参数和真的一致 (setting, history, action)
    #         它把收到的 history 存下来，返回一个固定字符串
    record_history = []
    g_id: int

    def fake_play_turn(setting, history, action, lore, language="zh"):
        record_history.append(history)
        return "fake_play_turn"

    # TODO 2: monkeypatch 把 "tasks.play_turn" 换成它
    monkeypatch.setattr("text_based.tasks.play_turn", fake_play_turn)
    # TODO 3: 用 Session(fresh_db) 往临时库里插：
    #         一个 Game；回合1（done，有叙事）；回合2（pending，没叙事）
    with Session(fresh_db) as session:
        _game = Game(player_name="Eric", setting="a dark forest")
        session.add(_game)
        session.commit()
        session.add(
            Turn(
                game_id=_game.id,
                turn_number=1,
                action="action1",
                narrative="narrative",
                status="done",
            )
        )
        session.add(
            Turn(
                game_id=_game.id,
                turn_number=2,
                action="action2",
                narrative=None,
                status="pending",
            )
        )
        session.commit()
        g_id = _game.id
        # TODO 4: 直接调用 process_turn(game_id, 2)
    process_turn(g_id, 2)

    # TODO 5: 重新开一个 Session 查回合2：status 是 done，narrative 是假函数返回的那串
    #         再查回合1：没有被改动
    #         再断言：假函数收到的 history 只有回合1（长度 1，不含回合2）
    with Session(fresh_db) as _session:
        _turn = _session.get(Turn, (g_id, 2))
        assert _turn.status == "done"
        assert _turn.narrative == "fake_play_turn"
        turn1 = _session.get(Turn, (g_id, 1))
        assert turn1.action == "action1"
        assert turn1.narrative == "narrative"
        assert turn1.status == "done"
        assert len(record_history[0]) == 1


def test_process_turn_failure(fresh_db, monkeypatch):
    # TODO 1: 写一个会 raise RuntimeError("boom") 的假 play_turn，换进 "tasks.play_turn"
    def runtime_error_playturn(setting, history, action, lore, language="zh"):
        raise RuntimeError("boom")

    monkeypatch.setattr("text_based.tasks.play_turn", runtime_error_playturn)
    # TODO 2: 插入一个 Game 和一条 pending 的回合
    game_id: int
    with Session(fresh_db) as session:
        _game = Game(setting="setting", player_name="Eric")
        session.add(_game)
        session.commit()
        game_id = _game.id
        _turn = Turn(
            game_id=_game.id, turn_number=1, action="action1", status="pending"
        )
        session.add(_turn)
        session.commit()
    # TODO 3: with pytest.raises(RuntimeError): process_turn(game_id, 1)
    with pytest.raises(RuntimeError, match="boom"):
        process_turn(game_id, 1)
    # TODO 4: 重新开 Session 查：这条回合 status == "failed"
    with Session(fresh_db) as session:
        _turn = session.get(Turn, (game_id, 1))
        assert _turn.status == "failed"


def test_process_turn_passes_lore_to_play_turn(fresh_db, monkeypatch):
    # TODO 3a: 准备数据：建一个 game 和一个 pending 的 turn
    #   参照你其他 test 里怎么建的（走 API，或直接往 sqlite 插）
    game_id: int
    with Session(fresh_db) as session:
        _game = Game(setting="test", player_name="Eric")
        session.add(_game)
        session.commit()
        game_id = _game.id
        _turn = Turn(
            game_id=_game.id, turn_number=1, action="action1", status="pending"
        )
        session.add(_turn)
        session.commit()

    # TODO 3b: 假的 search_lore，返回你指定的内容
    #   def fake_search(query, k=3): return [("设定甲", 0.5), ("设定乙", 0.6)]
    #   返回结构要和真的 search_lore 一致
    #   monkeypatch.setattr("text_based.tasks.search_lore_hybrid", fake_search)
    def fake_search(query, k=3, game_id=None, language="zh"):
        return [("设定甲", 0.5), ("设定乙", 0.6)]

    monkeypatch.setattr("text_based.tasks.search_lore_hybrid", fake_search)

    # TODO 3c: 假的 play_turn，记录它收到了什么
    #   提示：用一个字典或列表在外面接住参数
    #   monkeypatch.setattr("text_based.tasks.play_turn", fake_play)
    fake_play_lore = []

    def fake_play(setting, history, action, lore, language="zh"):
        nonlocal fake_play_lore
        fake_play_lore = lore
        return "fake nar"

    monkeypatch.setattr("text_based.tasks.play_turn", fake_play)
    # TODO 3d: 直接调用 process_turn(game_id, turn_number)
    #   提示：Celery 任务可以当普通函数调，不需要队列
    process_turn(game_id, 1)
    # TODO 3e: 断言
    #   - play_turn 收到的 lore == ["设定甲", "设定乙"]
    #   - turn 的状态变成了 "done"，narrative 是假 play_turn 返回的内容
    with Session(fresh_db) as session:
        _turn = session.scalars(
            select(Turn).where(Turn.game_id == game_id, Turn.turn_number == 1)
        ).first()
        assert fake_play_lore == ["设定甲", "设定乙"]
        assert _turn.status == "done"
        assert _turn.narrative == "fake nar"


def test_process_turn_fails_when_search_lore_raises(fresh_db, monkeypatch):
    # TODO 3f: 假的 search_lore 直接 raise 一个异常
    def raise_search(query, k=3, game_id=None, language="zh"):
        raise RuntimeError("boom")

    monkeypatch.setattr("text_based.tasks.search_lore_hybrid", raise_search)
    # TODO 3g: 用 pytest.raises 调用 process_turn
    game_id: int
    with Session(fresh_db) as session:
        _game = Game(setting="test", player_name="Eric")
        session.add(_game)
        session.commit()
        game_id = _game.id
        _turn = Turn(
            game_id=_game.id, turn_number=1, action="action1", status="pending"
        )
        session.add(_turn)
        session.commit()
    with pytest.raises(RuntimeError, match="boom"):
        process_turn(game_id, 1)
        # TODO 3h: 断言 turn 的状态变成 "failed"
    with Session(fresh_db) as session:
        _turn = session.scalars(
            select(Turn).where(Turn.game_id == game_id, Turn.turn_number == 1)
        ).first()
        assert _turn.status == "failed"


def test_process_turn_passes_game_id_to_search(fresh_db, monkeypatch):
    seen = {}

    def fake_search(query, k=3, *, game_id=None, language="zh"):
        seen["game_id"] = game_id
        return [("设定甲", 0.5)]

    def fake_play(setting, history, action, lore, language="zh"):
        return "fake narrative"

    monkeypatch.setattr("text_based.tasks.search_lore_hybrid", fake_search)
    monkeypatch.setattr("text_based.tasks.play_turn", fake_play)

    with Session(fresh_db) as session:
        # 先占掉 id=1，让被测的游戏 id 不是 1
        session.add(Game(setting="other", player_name="Other"))
        game = Game(setting="test", player_name="Eric")
        session.add(game)
        session.commit()
        game_id = game.id
        session.add(
            Turn(game_id=game_id, turn_number=1, action="action1", status="pending")
        )
        session.commit()

    assert game_id != 1

    process_turn(game_id, 1)

    assert seen["game_id"] == game_id
