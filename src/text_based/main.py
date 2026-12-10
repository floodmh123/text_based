import logging
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from text_based import play, service
from text_based.config import settings
from text_based.db import engine
from text_based.models import Game
from text_based.schemas import GameCreate, GameOut, LoreUpload, TurnCreate, TurnOut

logger = logging.getLogger(__name__)


def require_api_key(x_api_key: str = Header()):
    api_key = settings.api_key.get_secret_value()
    if not secrets.compare_digest(x_api_key.encode(), api_key.encode()):
        raise HTTPException(status_code=401, detail="api_key not matched")


app = FastAPI(dependencies=[Depends(require_api_key)])
app.include_router(play.router)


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


@app.post("/games", response_model=GameOut)
def create_game_route(body: GameCreate):
    return service.create_game(body)


@app.post("/games/{game_id}/turns", status_code=202, response_model=TurnOut)
def submit_turn_route(game_id: int, body: TurnCreate):
    return service.submit_turn(game_id, body.action, language=body.language)


@app.get("/games/{game_id}", response_model=GameOut)
def get_game_route(game_id: int):
    return service.get_game_view(game_id)


@app.put("/games/{game_id}/lore")
def upload_lore_route(game_id: int, body: LoreUpload):
    return service.upload_lore(game_id, body.text)
