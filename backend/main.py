from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from routes.conversations import router as conversations_router
from routes.projects import router as projects_router
from routes.auth import router as auth_router


app = FastAPI(title="ManagerPilot API")

app.include_router(projects_router)
app.include_router(conversations_router)
app.include_router(auth_router)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


# In deployment, serve the built React app from the same origin as the API.
# Locally, this directory may not exist while using Vite's development server.
frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"

if frontend_dist.is_dir():
    app.mount(
        "/",
        StaticFiles(directory=str(frontend_dist), html=True),
        name="frontend",
    )