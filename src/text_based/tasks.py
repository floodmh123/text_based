import logging

from celery import Celery
from sqlalchemy import select
from sqlalchemy.orm import Session

from text_based.config import settings
from text_based.db import engine
from text_based.game_logic import play_turn
from text_based.models import Game, Turn
from text_based.rag.retrieval import search_lore_hybrid
from text_based.schemas import TurnOut

app = Celery("text_based", broker=settings.redis_url)
logger = logging.getLogger(__name__)


@app.task
def process_turn(game_id, turn_number, language="zh"):
    with Session(engine) as session:
        _game = session.get(Game, game_id)
        if _game is None:
            raise RuntimeError("游戏不存在")
        stmt = select(Turn).where(
            Turn.game_id == game_id, Turn.turn_number == turn_number
        )
        _turn = session.scalars(stmt).first()
        if _turn is None:
            raise RuntimeError("回合不存在")
        stmt = (
            select(Turn)
            .where(Turn.game_id == game_id, Turn.status == "done")
            .order_by(Turn.turn_number)
        )  # stmt 重载，毕竟之前的也不需要了
        done_turns = session.scalars(stmt).all()
        list_of_turn_out = []
        for d_turn in done_turns:
            list_of_turn_out.append(
                TurnOut(
                    turn_number=d_turn.turn_number,
                    action=d_turn.action,
                    narrative=d_turn.narrative,
                    status=d_turn.status,
                )
            )
        lore = []
        try:
            hits = search_lore_hybrid(
                _turn.action, game_id=_game.id, language=language
            )
            for hit in hits:
                logger.info(
                    "lore game=%s turn=%s score=%.3f %s",
                    game_id,
                    turn_number,
                    hit[1],
                    hit[0][:30],
                )
                lore.append(hit[0])
            nar = play_turn(
                _game.setting, list_of_turn_out, _turn.action, lore, language=language
            )
        except Exception:
            _turn.status = "failed"
            session.commit()
            raise
        _turn.narrative = nar
        _turn.status = "done"
        session.commit()
