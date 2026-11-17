from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from text_based.models import Game, Turn

engine = create_engine("sqlite:///game.db")

with Session(engine) as session:
    game = session.get(Game, 1)
    print(game.player_name)
    stmt = select(Turn).where(Turn.game_id == game.id).order_by(Turn.turn_number)
    turns = session.scalars(stmt).all()
    for turn in turns:
        print(turn.turn_number)
        print(turn.action)
        print(turn.narrative)
