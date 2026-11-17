from openai import OpenAI

from text_based.config import settings
from text_based.schemas import TurnOut

client = OpenAI(api_key=settings.openai_api_key.get_secret_value())


def play_turn(
    setting: str, history: list[TurnOut], action: str, lore: list[str] | None = None
) -> str:
    model = settings.model
    _content = []
    for turn_out in history:
        _content.append({"role": "user", "content": turn_out.action})
        _content.append({"role": "assistant", "content": turn_out.narrative})
    _content.append({"role": "user", "content": action})
    ins = (
        f"You are a text_based adventure game narrative, this is the setting: {setting}"
    )
    if lore:
        ins += "\n\n世界设定参考: 以下设定仅在与玩家行动相关时参考；不相关的忽略，不要硬塞进剧情。\n"
        ins += "\n---\n".join(lore)
    response = client.responses.create(
        model=model,
        input=_content,
        instructions=ins,
    )
    return response.output_text


if __name__ == "__main__":
    print(play_turn("地牢", [], "打开门"))
    h = [TurnOut(turn_number=1, action="打开门", narrative="门后是一条漆黑的走廊。")]
    print(play_turn("地牢", h, "我往里走"))
