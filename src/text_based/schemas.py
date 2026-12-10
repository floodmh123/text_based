from typing import Literal

from pydantic import BaseModel, Field


class GameCreate(BaseModel):  # 创建游戏时，客户端要交什么
    player_name: str = Field(min_length=1, max_length=50)
    setting: str = Field(min_length=1, max_length=1000)


class TurnCreate(BaseModel):  # 提交行动时，客户端要交什么
    action: str = Field(min_length=1, max_length=500)
    language: Literal["zh", "en"] = "zh"  # 叙述和内置设定用哪种语言


class TurnOut(BaseModel):  # 一个回合，服务器返回什么
    turn_number: int
    action: str
    narrative: str | None
    status: str


class GameOut(BaseModel):  # 一局游戏，服务器返回什么
    game_id: int
    player_name: str
    setting: str
    turns: list[TurnOut]


class LoreUpload(BaseModel):
    # TODO 2: text: str，最少 1 个字符，最多 10000 个字符
    text: str = Field(min_length=1, max_length=10000)
