FROM node:22-slim AS build
WORKDIR /app
COPY aiu-web/package.json aiu-web/package-lock.json ./
RUN npm ci
COPY aiu-web/ .
ARG VITE_API_URL
ARG VITE_WS_URL
ENV VITE_API_URL=$VITE_API_URL VITE_WS_URL=$VITE_WS_URL
RUN npm run build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
