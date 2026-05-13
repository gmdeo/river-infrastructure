from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import health, analysis, catchments, results

app = FastAPI(title="River Intelligence API", version="0.1.0")

# Dev-friendly CORS. Tighten in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(analysis.router)
app.include_router(catchments.router)
app.include_router(results.router)
