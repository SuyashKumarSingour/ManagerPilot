from fastapi import FastAPI

from routes.conversations import router as conversations_router
from routes.projects import router as projects_router
from routes.requirements import router as requirements_router

app = FastAPI(title="ManagerPilot API")

app.include_router(projects_router)
app.include_router(conversations_router)
app.include_router(requirements_router)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}