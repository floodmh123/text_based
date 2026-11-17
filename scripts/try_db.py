from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from text_based.models import Base, Game, Turn

engine = create_engine("sqlite:///game.db")
Base.metadata.create_all(engine)

with Session(engine) as session:
    # TODO 1: 造一个 Game（不用填 id），add，commit
    # TODO 2: 用 game.id 造两个 Turn（turn_number 分别是 1 和 2），add，commit
    _game = Game(player_name="PlayerName", setting="setting")
    session.add(_game)
    session.commit()
    _turn1 = Turn(
        turn_number=1, game_id=_game.id, action="action1", narrative="Narrative1"
    )
    _turn2 = Turn(
        turn_number=2, game_id=_game.id, action="action2", narrative="Narrative2"
    )
    session.add(_turn1)
    session.add(_turn2)
    session.commit()
