import { useState } from "react";
import Home from "./Home.jsx";
import Game from "./Game.jsx";

// 只有两个界面：首页（开始 / 继续）和游戏。用一个状态切换就够了，不需要路由。
export default function App() {
  const [gameId, setGameId] = useState(null);

  return gameId === null ? (
    <Home onOpen={setGameId} />
  ) : (
    <Game key={gameId} id={gameId} onBack={() => setGameId(null)} />
  );
}
