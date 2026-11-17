import os
import time

import httpx
from mcp.server import MCPServer

# TODO 1: API 地址，来源见上面"坑"；不要 import config
BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
MCP_TRANSPORT = os.getenv("MCP_TRANSPORT", "stdio")
API_KEY = os.getenv("API_KEY", "WRONG")

mcp = MCPServer("TextAdventure")


@mcp.tool()
def create_game(player_name: str, setting: str) -> str:
    """创建一个游戏，参数需要玩家姓名，和游戏世界设定，返回一个游戏编号id"""
    # TODO 3: POST /games，json 带上两个字段
    r = httpx.post(
        BASE_URL + "/games",
        json={"player_name": player_name, "setting": setting},
        timeout=10,
        headers={"X-API-Key": API_KEY},
    )
    if r.status_code != 200:
        if r.status_code == 401:
            return "服务端认证失败，请检查 API_KEY 配置"
        return f"创建游戏时发生错误，状态码：{r.status_code}"
    # TODO 4: 返回给 AI 的内容里必须包含 game_id（后面的工具要用）
    return f"游戏已创建，game_id = {r.json()['game_id']}。现在可以用 submit_turn 提交玩家的第一个行动。"


@mcp.tool()
def submit_turn(game_id: int, action: str) -> str:
    """用于提交一个回合的行动，返回该行动后果的旁白 或者 出错后的失败说明。参数需求：当前回合应该属于的游戏的id，玩家提交的该回合的行动"""
    # TODO 6: POST /games/{game_id}/turns，拿到响应里的 turn_number
    r = httpx.post(
        BASE_URL + f"/games/{game_id}/turns",
        json={"action": action},
        timeout=10,
        headers={"X-API-Key": API_KEY},
    )
    if r.status_code == 404:
        return "该游戏编号不存在"
    elif r.status_code == 409:
        return "上一回合还未生成完毕"
    elif r.status_code == 422:
        return "action为空，行为不可为空"
    elif r.status_code == 500:
        return "internal service error"
    elif r.status_code == 503:
        return "服务暂时不可用，请稍后重试"
    elif r.status_code == 401:
        return "服务端认证失败，请检查 API_KEY 配置"
    # TODO 7: 循环轮询 GET /games/{game_id}：
    #         找到 turn_number 对应的那个回合，看 status
    #         done -> 返回 narrative；failed -> 返回失败说明
    #         每次间隔 1 秒，最多等约 30 秒，超时返回"还没生成好"
    for i in range(30):
        get_game = httpx.get(
            BASE_URL + f"/games/{game_id}", timeout=10, headers={"X-API-Key": API_KEY}
        )
        if get_game.status_code == 404:
            return "该游戏不存在"
        target = r.json()["turn_number"]
        turns = get_game.json()["turns"]
        cur_turn: dict | None = None
        for t in turns:
            if t["turn_number"] == target:
                cur_turn = t
                break
        if cur_turn is None:
            return "出现未知错误，当前回合没有存入数据库"
        if cur_turn["status"] == "done":
            return cur_turn["narrative"]
        elif cur_turn["status"] == "failed":
            return "回合生成失败，可以用这个函数重试"
        time.sleep(1)
    return "30s 超时等待回合生成。"
    # TODO 8: HTTP 出错怎么办？409 / 404 / 503 时 AI 需要读得懂的文字，而不是 Python 异常
    # 这个写在r赋值之后判断


@mcp.tool()
def get_game_state(game_id: int) -> str:
    """submit_turn 超时之后或者想回顾剧情时使用这个函数读取游戏内容,返回失败说明或者最多三个回合内的内容，参数game_id需要你想要读取的那个游戏的编号"""
    # TODO 2: GET /games/{game_id}，带 timeout
    g = httpx.get(
        BASE_URL + f"/games/{game_id}", timeout=10, headers={"X-API-Key": API_KEY}
    )
    # TODO 3: 404 -> 返回"游戏不存在"；其他非 200 -> 返回兜底说明
    if g.status_code == 404:
        return "游戏编号不存在"
    elif g.status_code == 401:
        return "服务端认证失败，请检查 API_KEY 配置"
    elif g.status_code != 200:
        return "因为内部未知原因获取失败，可以重试"
    # TODO 4: 取出 turns 的最后几个
    turns = g.json()["turns"]
    if len(turns) <= 0:  # 不太可能小于零，不过以防万一
        return "目前没有回合，是新游戏！"
    turns_info = ""
    # TODO 5: 把每个回合格式化成一行或几行文字：
    #         第几回合 / 玩家行动 / 状态 / 叙事（pending 时 narrative 是 None，别直接拼进字符串）
    recent = turns[-3:]
    for turn in recent:
        stmt = (
            f"第{turn['turn_number']}回合：\t"
            + f"1. 玩家行动：{turn['action']}\t"
            + f"2. 状态：{turn['status']}\t"
            + f"3. 叙事：{(turn['narrative'] if turn['status'] == 'done' else '生成失败或尚未生成')}"
        )
        turns_info += stmt + "\n"
    # TODO 6: 如果最后一个回合是 pending，在结尾加一句提示
    if turns[-1]["status"] == "pending":
        turns_info += "注意！最后一个回合还在生成中！"
    elif turns[-1]["status"] == "failed":
        turns_info += "注意！最后一个回合生成失败了，用submit_turn重试！"
    # TODO 7: 一个回合都没有时（新游戏）返回什么？
    return turns_info


@mcp.tool()
def upload_lore(game_id: int, text: str) -> str:
    """为某个游戏上传自定义世界设定，会替换这个游戏原有的设定。
    text 是 Markdown，每个设定条目用 `## 标题` 开头，一个条目只写一件事，
    每条建议不超过 300 字；全文不超过 10000 字。"""
    r = httpx.put(
        f"{BASE_URL}/games/{game_id}/lore",
        json={"text": text},
        headers={"X-API-Key": API_KEY},
        timeout=50,
    )
    if r.status_code == 200:
        return f"已上传 {r.json()['chunks']} 块设定"
    elif r.status_code == 401:
        return "服务端认证失败"
    elif r.status_code == 404:
        return "游戏不存在"
    elif r.status_code == 422:
        return r.json()["detail"]
    else:
        return f"failed, status code: {r.status_code}"


# TODO 1: 读环境变量 MCP_TRANSPORT，默认 "stdio"
# done on the top
if __name__ == "__main__":
    if MCP_TRANSPORT == "stdio":
        mcp.run()
    elif MCP_TRANSPORT == "streamable-http":
        mcp.run(transport="streamable-http", host="0.0.0.0", port=8001)
    else:
        raise RuntimeError("mcp transport 出错")
