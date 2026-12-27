# trixie: the sqlite3 prebuilt binary needs a recent glibc
FROM node:22-trixie-slim
WORKDIR /app
COPY aiu-backend/package.json aiu-backend/package-lock.json ./
RUN npm ci --omit=dev
COPY aiu-backend/src ./src
CMD ["node", "src/index.js"]
