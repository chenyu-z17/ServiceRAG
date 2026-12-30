# 前端构建阶段
FROM node:22-alpine AS build

WORKDIR /web

# 1. 安装锁定依赖，利用 Docker 层缓存
COPY package.json package-lock.json ./
RUN npm ci

# 2. 复制源码并执行 TypeScript 校验与 Vite 构建
COPY . .
ARG VITE_API_BASE_URL=
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

# 运行阶段
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
