FROM node:24.22.3-bookworm-slim AS build

WORKDIR /app

ARG VITE_TILE_URL=""
ARG VITE_TILE_ATTRIBUTION=""
ENV VITE_TILE_URL=$VITE_TILE_URL
ENV VITE_TILE_ATTRIBUTION=$VITE_TILE_ATTRIBUTION

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:1.31.0-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
