import logging
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException
from kombu.exceptions import OperationalError as QueueUnavailableError
from sqlalchemy import select
from sqlalchemy.orm import Session

from text_based.config import settings
from text_based.db import engine
from text_based.models import Game, Turn
from text_based.rag.ingest import ingest_text
from text_based.schemas import GameCreate, GameOut, LoreUpload, TurnCreate, TurnOut
from text_based.tasks import process_turn

logger = logging.getLogger(__name__)


def require_api_key(x_api_key: str = Header()):
    api_key = settings.api_key.get_secret_value()
    if not secrets.compare_digest(x_api_key.encode(), api_key.encode()):
        raise HTTPException(status_code=401, detail="api_key not matched")


app = FastAPI(dependencies=[Depends(require_api_key)])


@app.post("/games", response_model=GameOut)
def create_game(body: GameCreate):
    with Session(engine) as session:
        # TODO 1: 用 body 的字段造一个 Game（不填 id)
        p_n = body.player_name
        _setting = body.setting
        _game = Game(player_name=p_n, setting=_setting)

        # TODO 2: add，commit
        session.add(_game)
        session.commit()

        # TODO 3: 用 game 的字段造一个 GameOut 并返回（turns 是空列表）
        g_out = GameOut(
            game_id=_game.id,
            player_name=_game.player_name,
            setting=_game.setting,
            turns=[],
        )
        return g_out


@app.post("/games/{game_id}/turns", status_code=202, response_model=TurnOut)
def submit_turn(game_id: int, body: TurnCreate):
    with Session(engine) as session:
        # TODO 1: 取游戏，None 就 404（不变）
        _game = session.get(Game, game_id)
        if _game is None:
            raise HTTPException(status_code=404, detail="游戏不存在")
        # TODO 2: 数一数这一局已有几个回合，算出 new_turn_number（不变）
        stmt = select(Turn).where(Turn.game_id == game_id).order_by(Turn.turn_number)
        turns = session.scalars(stmt).all()
        t_len = len(turns)
        new_turn_num = t_len + 1
        # TODO 3: 【新】上一回合还在 pending 吗？见下面的设计问题
        if t_len > 0:
            last_turn = turns[-1]
            if last_turn.status == "pending":  # 并不考虑failed 情况，默认废弃failed
                raise HTTPException(
                    status_code=409, detail="上一回合尚未生成完毕！请稍等片刻。"
                )
        # TODO 4: 造 Turn：status="pending"，不传 narrative
        #         add, commit
        _turn = Turn(
            game_id=_game.id,
            turn_number=new_turn_num,
            action=body.action,
            narrative=None,
            status="pending",
        )
        session.add(_turn)
        session.commit()
        # TODO 5: try 包住 process_turn.delay(...)
        #       except OperationalError:   ← kombu 的那个
        #           TODO: 把 _turn.status 改成 "failed"，commit
        #           TODO: raise HTTPException(503, ...)
        try:
            process_turn.delay(game_id, new_turn_num)
        except QueueUnavailableError:
            _turn.status = "failed"
            session.commit()
            logger.exception("投递任务失败 game_id=%s turn=%s", game_id, new_turn_num)
            raise HTTPException(503, "服务暂时不可用，请稍后重试")
        # TODO 6: 返回 TurnOut（narrative 现在是空的）
        return TurnOut(
            turn_number=_turn.turn_number,
            action=_turn.action,
            narrative=None,
            status="pending",
        )


@app.get("/games/{game_id}", response_model=GameOut)
def get_game(game_id: int):
    with Session(engine) as session:
        # TODO 1: session.get 取游戏，None 就 raise 404
        _game = session.get(Game, game_id)
        if _game is None:
            raise HTTPException(status_code=404, detail="The game doesn't exist")
        # TODO 2: select 取这一局的所有回合（按 turn_number 排序）
        stmt = select(Turn).where(Turn.game_id == game_id).order_by(Turn.turn_number)
        turns = session.scalars(stmt).all()
        # TODO 3: 把每个 Turn 对象转成 TurnOut，组成一个 list
        turn_out_list = []
        for turn in turns:
            t_out = TurnOut(
                turn_number=turn.turn_number,
                action=turn.action,
                narrative=turn.narrative,
                status=turn.status,
            )
            turn_out_list.append(t_out)
        # TODO 4: 返回 GameOut
        g_out = GameOut(
            game_id=_game.id,
            player_name=_game.player_name,
            setting=_game.setting,
            turns=turn_out_list,
        )
        return g_out


@app.get("/games", response_model=list[GameOut])
def get_game_list():
    game_list = []
    with Session(engine) as session:
        stmt = select(Game).order_by(Game.id)
        g_list = session.scalars(stmt).all()
        for _game in g_list:
            game_list.append(
                GameOut(
                    game_id=_game.id,
                    player_name=_game.player_name,
                    setting=_game.setting,
                    turns=[],
                )
            )
    return game_list


@app.put("/games/{game_id}/lore")
def upload_lore(game_id: int, body: LoreUpload):
    with Session(engine) as session:
        _game = session.get(Game, game_id)
        if _game is None:
            raise HTTPException(status_code=404, detail="Game not found")
    try:
        len = ingest_text(body.text, f"upload_{game_id}", game_id, 40)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("lore ingest failed game=%s", game_id)
        raise HTTPException(502, detail="设定处理失败，请稍后重试")

    return {"chunks": len}
