// If you serve the frontend from FastAPI (recommended) the relative path below just works.
// If you serve it separately (e.g. `python -m http.server 5500`), use: "http://localhost:8000/api/v1"
// and make sure that origin is listed in CORS_ORIGINS in backend/.env.
window.DIGIKUL_API_BASE = "/api/v1";
