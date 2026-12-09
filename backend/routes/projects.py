from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth_dependencies import get_current_user
from database import engine
from models import Project, User

router = APIRouter(prefix="/api/projects", tags=["Projects"])


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


@router.post("", status_code=201)
def create_project(
    data: ProjectCreate,
    current_user: User = Depends(get_current_user),
):
    project_name = data.name.strip()

    if not project_name:
        raise HTTPException(status_code=400, detail="Project name cannot be empty.")

    with Session(engine) as session:
        project = Project(name=project_name, owner_id=current_user.id)
        session.add(project)
        session.commit()
        session.refresh(project)

        return {"id": project.id, "name": project.name}


@router.get("")
def list_projects(current_user: User = Depends(get_current_user)):
    with Session(engine) as session:
        statement = select(Project).where(Project.owner_id == current_user.id)
        projects = session.scalars(statement).all()

        return [
            {"id": project.id, "name": project.name}
            for project in projects
        ]