# ConcreteAI Frontend

Premium React interface for the ConcreteAI FastAPI backend. The frontend is a Vite + React + TypeScript application styled with Tailwind CSS, animated with Framer Motion, and uses Recharts for backend-derived metric visualization.

All prediction, Grad-CAM, model and metric values come from the running backend. No results are mocked or synthesized in the browser.

## Run locally

From the project root (`C:\ConcreteAI project`):

```powershell
cd .\frontend
npm install
npm run dev
```

Open <http://127.0.0.1:5173>.

The backend must be running at `http://127.0.0.1:8000` with CORS allowing the Vite origin. See the backend README for its startup command.

## Environment

Copy `.env.example` to `.env` only if the backend is not on the default origin:

```powershell
Copy-Item .\.env.example .\.env
```

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000` | Backend origin, without a trailing slash |
| `VITE_API_TIMEOUT_MS` | `300000` | Per-request timeout in milliseconds |
| `VITE_MAX_UPLOAD_MB` | `10` | Client-side upload validation limit |

No secrets are stored in frontend environment files.

## Build

```powershell
npm run build
npm run preview
```

## Structure

```text
frontend/
  src/
    components/
      charts/          Recharts metric visualization
      dashboard/       Status, model and performance overview cards
      detection/       Upload, model selection, results and Grad-CAM views
      layout/          Sidebar, top bar, mobile navigation, page header
      ui/              Buttons, cards, states, progress and lightbox primitives
    context/           System data, analysis state, navigation and toasts
    lib/               Typed API client, validation, formatting and helpers
    pages/             Five primary application sections
    types/             Backend response contracts
    App.tsx
    index.css
    main.tsx
```

## Integrated endpoints

- `GET /api/health`
- `GET /api/models`
- `GET /api/metrics`
- `POST /api/predict`
- `POST /api/gradcam`
