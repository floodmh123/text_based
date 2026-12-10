import logging

from fastapi import HTTPException
from kombu.exceptions import OperationalError as QueueUnavailableError
from sqlalchemy import select
from sqlalchemy.orm import Session

from text_based.db import engine
from text_based.models import Game, Turn
from text_based.rag.ingest import ingest_text
from text_based.schemas import GameCreate, GameOut, TurnOut
from text_based.tasks import process_turn

logger = logging.getLogger(__name__)
MAX_LORE_CHUNKS = 40


def _get_game(session: Session, game_id: int, owner_id: str | None) -> Game:
    g = session.get(Game, game_id)
    if (g is None) or (not owner_id is None and g.owner_id != owner_id):
        raise HTTPException(404, "游戏不存在")
    return g


def create_game(body: GameCreate, owner_id: str | None = None) -> GameOut:
    with Session(engine) as session:
        g = Game(player_name=body.player_name, setting=body.setting, owner_id=owner_id)
        session.add(g)
        session.commit()
        return GameOut(
            player_name=g.player_name, game_id=g.id, setting=g.setting, turns=[]
        )


def get_game_view(game_id: int, owner_id: str | None = None) -> GameOut:
    with Session(engine) as session:
        g = _get_game(session, game_id, owner_id)
        stmt = select(Turn).where(Turn.game_id == game_id).order_by(Turn.turn_number)
        turns = session.scalars(stmt).all()
        t_list = []
        for t in turns:
            t_list.append(
                TurnOut(
                    turn_number=t.turn_number,
                    action=t.action,
                    narrative=t.narrative,
                    status=t.status,
                )
            )
        return GameOut(
            game_id=g.id, player_name=g.player_name, setting=g.setting, turns=t_list
        )


def submit_turn(
    game_id: int, action: str, owner_id: str | None = None, language: str = "zh"
) -> TurnOut:
    # TODO 4: 搬 main.py 的 submit_turn（body.action 改成 action），
    #         开头的 session.get + 404 换成 _get_game
    with Session(engine) as session:
        _game = _get_game(session, game_id, owner_id)
        stmt = select(Turn).where(Turn.game_id == game_id).order_by(Turn.turn_number)
        turns = session.scalars(stmt).all()
        t_len = len(turns)
        new_turn_num = t_len + 1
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
            action=action,
            narrative=None,
            status="pending",
        )
        session.add(_turn)
        session.commit()
        try:
            process_turn.delay(game_id, new_turn_num, language)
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


def upload_lore(game_id: int, text: str, owner_id: str | None = None) -> dict:
    with Session(engine) as session:
        _game = _get_game(session, game_id, owner_id)
    try:
        n_chunks = ingest_text(text, f"upload_{game_id}", game_id, MAX_LORE_CHUNKS)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.exception("lore ingest failed game=%s", game_id)
        raise HTTPException(502, detail="设定处理失败，请稍后重试")

    return {"chunks": n_chunks}
