from fastapi.testclient import TestClient
from kombu.exceptions import OperationalError  # 放文件顶部

from text_based.main import app
from text_based.config import settings


client = TestClient(app, headers={"X-API-Key": settings.api_key.get_secret_value()})


def test_create_game():
    r = client.post("/games", json={"player_name": "Eric", "setting": "地牢"})
    # TODO B: 断言状态码是 200，game_id 是 1，turns 是空列表
    assert r.status_code == 200
    assert r.json()["turns"] == []
    assert r.json()["game_id"] == 1


def test_submit_turn_game_not_found():
    # TODO C: 对 /games/999/turns 发请求，断言 404
    r = client.post("/games/999/turns", json={"action": "进行一个动作"})
    assert r.status_code == 404


def test_submit_turn_empty_action():
    client.post("/games", json={"player_name": "Eric", "setting": "地牢"})
    r = client.post("/games/1/turns", json={"action": ""})
    assert r.status_code == 422
    # TODO D: 先建游戏，再发空 action，断言 422


def test_submit_turn_returns_pending(fake_queue):
    # TODO 1: 建一个游戏，拿到 game_id
    r = client.post("/games", json={"player_name": "Eric", "setting": "测试房间"})
    game_id = r.json()["game_id"]
    # TODO 2: POST /games/{game_id}/turns，body 里给一个 action
    b = client.post(f"/games/{game_id}/turns", json={"action": "进行一个测试"})
    # TODO 3: 断言：状态码 202；JSON 里 status 是 "pending"；narrative 是 None
    assert b.status_code == 202
    assert b.json()["status"] == "pending"
    assert b.json()["narrative"] is None
    # TODO 4: 断言：fake_queue.calls 只有一条，参数是 (game_id, 1)
    assert len(fake_queue.calls) == 1
    assert fake_queue.calls[0] == (game_id, 1, "zh")


def test_submit_turn_conflict_when_previous_pending(fake_queue):
    # TODO: 建游戏 → 提交一次 → 立刻再提交一次
    r = client.post("/games", json={"player_name": "Eric", "setting": "测试房间"})
    game_id = r.json()["game_id"]
    b = client.post(f"/games/{game_id}/turns", json={"action": "进行一个测试"})
    q = client.post(f"/games/{game_id}/turns", json={"action": "进行一个测试"})
    # 断言：第二次是 409；fake_queue.calls 的长度仍然是 1
    assert q.status_code == 409
    assert len(fake_queue.calls) == 1


def test_get_game_shows_pending_turn():
    # TODO: 建游戏 → 提交一次 → GET /games/{game_id}
    r = client.post("/games", json={"player_name": "Eric", "setting": "测试房间"})
    game_id = r.json()["game_id"]
    b = client.post(f"/games/{game_id}/turns", json={"action": "进行一个测试"})
    q = client.get(f"/games/{game_id}")
    # 断言：200；turns 里有一条，status 是 "pending"，narrative 是 None
    assert q.status_code == 200
    assert q.json()["turns"][0]["status"] == "pending"
    assert q.json()["turns"][0]["narrative"] is None


class BrokenTask:
    def delay(self, *args):
        raise OperationalError("boom")


def test_submit_turn_returns_503_when_queue_unavailable(monkeypatch):
    # 覆盖 conftest 里 autouse 的 fake_queue：后 patch 的生效
    monkeypatch.setattr("text_based.service.process_turn", BrokenTask())

    r = client.post("/games", json={"player_name": "Eric", "setting": "森林"})
    game_id = r.json()["game_id"]

    # 第一次提交：队列坏了 -> 503
    a = client.post(f"/games/{game_id}/turns", json={"action": "向前走"})
    assert a.status_code == 503

    # 这个回合应该被标成 failed，而不是一直 pending
    g = client.get(f"/games/{game_id}")
    assert g.json()["turns"][0]["status"] == "failed"

    # 第二次提交：failed 不能挡路，所以还是 503 而不是 409
    b = client.post(f"/games/{game_id}/turns", json={"action": "再走一步"})
    assert b.status_code == 503


def test_missing_api_key_returns_422():
    anon = TestClient(app)  # 不带任何请求头
    r = anon.get("/games")
    assert r.status_code == 422


def test_wrong_api_key_returns_401_and_creates_nothing():
    bad = TestClient(app, headers={"X-API-Key": "wrong"})
    r = bad.post("/games", json={"player_name": "Eric", "setting": "地牢"})
    assert r.status_code == 401
    # 门卫在路由之前就拦下了：用正确的密钥查，库里应该什么都没有
    assert client.get("/games").json() == []


def test_action_too_long_returns_422(fake_queue):
    client.post("/games", json={"player_name": "Eric", "setting": "地牢"})
    r = client.post("/games/1/turns", json={"action": "a" * 501})
    assert r.status_code == 422
    assert fake_queue.calls == []  # 被拒绝的请求不能进队列


def test_action_at_limit_is_accepted(fake_queue):
    client.post("/games", json={"player_name": "Eric", "setting": "地牢"})
    r = client.post("/games/1/turns", json={"action": "a" * 500})
    assert r.status_code == 202  # 刚好 500 个字符，边界上应该通过
    assert len(fake_queue.calls) == 1


def test_upload_lore_game_not_found():
    r = client.put("/games/999/lore", json={"text": "## a\nb"})
    assert r.status_code == 404


def test_upload_lore_too_long_is_rejected(monkeypatch):
    calls = []

    def fake_ingest(text, source, game_id, max_chunks=None):
        calls.append(game_id)
        return 1

    monkeypatch.setattr("text_based.service.ingest_text", fake_ingest)
    r = client.post("/games", json={"player_name": "Eric", "setting": "地牢"})
    game_id = r.json()["game_id"]

    r = client.put(f"/games/{game_id}/lore", json={"text": "a" * 10001})
    assert r.status_code == 422
    assert calls == []  # 被拒绝的请求不能走到嵌入那一步


def test_upload_lore_value_error_returns_422(monkeypatch):
    def fake_ingest(text, source, game_id, max_chunks=None):
        raise ValueError("no headings")

    monkeypatch.setattr("text_based.service.ingest_text", fake_ingest)
    r = client.post("/games", json={"player_name": "Eric", "setting": "地牢"})
    game_id = r.json()["game_id"]

    r = client.put(f"/games/{game_id}/lore", json={"text": "没有标题的文本"})
    assert r.status_code == 422
    assert "no headings" in r.json()["detail"]


def test_upload_lore_other_error_returns_502(monkeypatch):
    def fake_ingest(text, source, game_id, max_chunks=None):
        raise RuntimeError("openai down")

    monkeypatch.setattr("text_based.service.ingest_text", fake_ingest)
    r = client.post("/games", json={"player_name": "Eric", "setting": "地牢"})
    game_id = r.json()["game_id"]

    r = client.put(f"/games/{game_id}/lore", json={"text": "## a\nb"})
    assert r.status_code == 502
    assert "openai down" not in r.text  # 内部报错不能泄露给调用方


def test_upload_lore_success(monkeypatch):
    seen = {}

    def fake_ingest(text, source, game_id, max_chunks=None):
        seen["game_id"] = game_id
        seen["max_chunks"] = max_chunks
        return 3

    monkeypatch.setattr("text_based.service.ingest_text", fake_ingest)
    r = client.post("/games", json={"player_name": "Eric", "setting": "地牢"})
    game_id = r.json()["game_id"]

    r = client.put(f"/games/{game_id}/lore", json={"text": "## a\nb"})
    assert r.status_code == 200
    assert r.json() == {"chunks": 3}
    assert seen["game_id"] == game_id
    assert seen["max_chunks"] == 40


A = "3f2504e0-4f89-41d3-9a0c-0305e82c3301"
B = "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d"
NEW_GAME = {"player_name": "Eric", "setting": "地牢"}


def player(pid):
    return {"X-Player-Id": pid}


def test_play_requires_valid_player_id():
    r = client.get("/play/games")  # 没带 X-Player-Id
    assert r.status_code == 422
    r = client.get("/play/games", headers=player("not-a-uuid"))
    assert r.status_code == 422


def test_play_games_are_isolated_between_players():
    r = client.post("/play/games", json=NEW_GAME, headers=player(A))
    assert r.status_code == 200

    mine = client.get("/play/games", headers=player(A)).json()
    assert len(mine) == 1
    assert mine[0]["player_name"] == "Eric"
    assert mine[0]["setting"] == "地牢"

    # 另一个玩家看不到
    assert client.get("/play/games", headers=player(B)).json() == []

    # 管理接口带着 API 密钥，能看到所有游戏，包括玩家创建的
    assert len(client.get("/games").json()) == 1


def test_play_create_game_limit():
    for _ in range(3):
        r = client.post("/play/games", json=NEW_GAME, headers=player(A))
        assert r.status_code == 200

    r = client.post("/play/games", json=NEW_GAME, headers=player(A))
    assert r.status_code == 429
    assert r.json()["detail"] == "每位玩家最多创建 3 局游戏。"

    # 上限是每个玩家各自的，不影响别人
    r = client.post("/play/games", json=NEW_GAME, headers=player(B))
    assert r.status_code == 200


def test_play_player_id_case_insensitive():
    client.post("/play/games", json=NEW_GAME, headers=player(A))
    r = client.get("/play/games", headers=player(A.upper()))
    assert len(r.json()) == 1


def make_game(pid):
    r = client.post(
        "/play/games",
        json={"player_name": "阿青", "setting": "雾港"},
        headers=player(pid),
    )
    assert r.status_code == 200
    return r.json()["game_id"]


def test_play_get_game_owner_ok_other_404():
    gid = make_game(A)
    assert client.get(f"/play/games/{gid}", headers=player(A)).status_code == 200
    assert client.get(f"/play/games/{gid}", headers=player(B)).status_code == 404


def test_play_submit_turn_and_pending_409():
    gid = make_game(A)
    r = client.post(
        f"/play/games/{gid}/turns", json={"action": "推开门"}, headers=player(A)
    )
    assert r.status_code == 202
    r = client.post(
        f"/play/games/{gid}/turns", json={"action": "再推一次"}, headers=player(A)
    )
    assert r.status_code == 409


def test_play_other_player_cannot_submit_turn():
    gid = make_game(A)
    r = client.post(
        f"/play/games/{gid}/turns", json={"action": "偷看"}, headers=player(B)
    )
    assert r.status_code == 404
    # 没有副作用：A 的局里仍然没有回合
    g = client.get(f"/play/games/{gid}", headers=player(A)).json()
    assert g["turns"] == []


def test_play_upload_lore_ok(monkeypatch):
    calls = []

    def fake_ingest(text, source, game_id, max_chunks=None):
        calls.append(game_id)
        return 2

    monkeypatch.setattr("text_based.service.ingest_text", fake_ingest)
    gid = make_game(A)
    r = client.put(
        f"/play/games/{gid}/lore", json={"text": "## 地点\n雾港"}, headers=player(A)
    )
    assert r.status_code == 200
    assert r.json() == {"chunks": 2}
    assert calls == [gid]


def test_play_other_player_cannot_upload_lore(monkeypatch):
    calls = []

    def fake_ingest(text, source, game_id, max_chunks=None):
        calls.append(game_id)
        return 1

    monkeypatch.setattr("text_based.service.ingest_text", fake_ingest)
    gid = make_game(A)
    r = client.put(
        f"/play/games/{gid}/lore", json={"text": "## 地点\n雾港"}, headers=player(B)
    )
    assert r.status_code == 404
    assert calls == []  # B 的请求根本没走到写入


def test_play_new_routes_require_player_id():
    gid = make_game(A)
    assert client.get(f"/play/games/{gid}").status_code == 422
    assert (
        client.post(f"/play/games/{gid}/turns", json={"action": "x"}).status_code == 422
    )
    assert (
        client.put(f"/play/games/{gid}/lore", json={"text": "## a\nb"}).status_code
        == 422
    )
