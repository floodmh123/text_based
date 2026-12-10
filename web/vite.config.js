import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// 开发时，浏览器请求 /api/xxx，这里把它改写成后端的 /play/xxx。
// 线上由 Caddy 做同样的事（见 Caddyfile），所以前端代码两边完全一样。
//
//   VITE_API_TARGET  后端地址，默认指向本目录下的 mock 服务器
//   API_KEY          连真实后端时填，开发代理会代替浏览器附带这个密钥
const target = process.env.VITE_API_TARGET || "http://127.0.0.1:8787";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, "/play"),
        headers: process.env.API_KEY ? { "X-API-Key": process.env.API_KEY } : {},
      },
    },
  },
});
