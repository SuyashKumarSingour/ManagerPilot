
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import engine
from models import Project

router = APIRouter(prefix="/api/projects", tags=["Projects"])


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


@router.post("", status_code=201)
def create_project(data: ProjectCreate):
    project_name = data.name.strip()

    if not project_name:
        raise HTTPException(status_code=400, detail="Project name cannot be empty.")

    with Session(engine) as session:
        project = Project(name=project_name)
        session.add(project)
        session.commit()
        session.refresh(project)

        return {"id": project.id, "name": project.name}


@router.get("")
def list_projects():
    with Session(engine) as session:
        projects = session.scalars(select(Project)).all()

        return [
            {"id": project.id, "name": project.name}
            for project in projects
        ]