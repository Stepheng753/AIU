# Frontend

React + TypeScript app built with Vite. It calls the API on its own origin: `/api`, and `/api/ws` (`ws` or `wss` to match the page). There is nothing to configure.

```bash
npm ci
npm run dev     # proxies /api to the backend on port 3001
npm test
npm run build
```

`../scripts/system.sh --dev` runs the backend and this dev server together. The browser keeps `token`, `theme` and `activeTheme` in `localStorage`.
