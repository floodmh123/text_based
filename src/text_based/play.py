import uuid

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from text_based import service
from text_based.db import engine
from text_based.models import Game, Turn
from text_based.schemas import GameCreate, GameOut, LoreUpload, TurnCreate, TurnOut

router = APIRouter(prefix="/play")
MAX_GAMES_PER_PLAYER = 3


def require_player(x_player_id: str = Header()) -> str:
    try:
        u = uuid.UUID(x_player_id)
    except ValueError as v:
        raise HTTPException(status_code=422, detail="invalid player_id format")
    return str(u)


@router.get("/games", response_model=list[GameOut])
def list_my_games(player: str = Depends(require_player)):
    with Session(engine) as session:
        stmt = select(Game).where(Game.owner_id == player).order_by(Game.id)
        games = session.scalars(stmt).all()
        game_list = []
        for g in games:
            stmt2 = select(Turn).where(Turn.game_id == g.id).order_by(Turn.turn_number)
            turns = session.scalars(stmt2).all()
            turn_list = []
            for t in turns:
                turn_list.append(
                    TurnOut(
                        turn_number=t.turn_number,
                        action=t.action,
                        narrative=t.narrative,
                        status=t.status,
                    )
                )
            game_list.append(
                GameOut(
                    game_id=g.id,
                    player_name=g.player_name,
                    setting=g.setting,
                    turns=turn_list,
                )
            )
        return game_list


@router.post("/games", response_model=GameOut)
def create_my_game(body: GameCreate, player: str = Depends(require_player)):
    with Session(engine) as session:
        stmt = select(func.count()).select_from(Game).where(Game.owner_id == player)
        n = session.scalar(stmt)
        if n >= MAX_GAMES_PER_PLAYER:
            raise HTTPException(
                429, f"每位玩家最多创建 {MAX_GAMES_PER_PLAYER} 局游戏。"
            )
    return service.create_game(body, player)


@router.get("/games/{game_id}", response_model=GameOut)
def get_my_game(game_id: int, player: str = Depends(require_player)):
    return service.get_game_view(game_id, owner_id=player)


@router.post("/games/{game_id}/turns", response_model=TurnOut, status_code=202)
def submit_my_turn(
    game_id: int, body: TurnCreate, player: str = Depends(require_player)
):
    return service.submit_turn(
        game_id, body.action, owner_id=player, language=body.language
    )


@router.put("/games/{game_id}/lore")
def upload_my_lore(
    game_id: int, body: LoreUpload, player: str = Depends(require_player)
):
    return service.upload_lore(game_id, body.text, owner_id=player)
