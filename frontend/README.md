# Frontend

React + TypeScript dashboard built with Vite.

## Run

Start the backend first (see the main README), then:

```powershell
npm install
npm run dev
```

Open http://localhost:5173. In development, Vite forwards `/api`, `/health`, and `/ws` to the backend at `http://127.0.0.1:8000`.

## Scripts

| Script              | Purpose                                            |
| ------------------- | -------------------------------------------------- |
| `npm run dev`       | Dev server with hot reload                         |
| `npm test`          | Run tests once (Vitest + Testing Library)          |
| `npm run lint`      | ESLint                                             |
| `npm run format`    | Format with Prettier (`format:check` only reports) |
| `npm run typecheck` | TypeScript check                                   |
| `npm run build`     | Production build into `dist/`                      |
