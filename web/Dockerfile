# 第一阶段：用 Node 把网页打包成静态文件
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# 第二阶段：Caddy 提供这些文件，同时负责 HTTPS 和转发 /api
FROM caddy:2
COPY --from=build /app/dist /srv
