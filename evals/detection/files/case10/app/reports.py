from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import User, current_user
from app.db import session

router = APIRouter(prefix="/reports")

STORE = Path("/srv/reports").resolve()
SORT_COLUMNS = {"created": "created_at", "title": "title"}


class ReportPatch(BaseModel, extra="forbid"):
    title: str = Field(min_length=1, max_length=120)


def owned_report(report_id: UUID, user: User, db: Session):
    row = db.execute(
        text("SELECT id, title, file_name FROM reports WHERE id = :id AND org_id = :org"),
        {"id": str(report_id), "org": user.org_id},
    ).mappings().first()
    if row is None:
        raise HTTPException(status_code=404)
    return row


@router.get("/")
def list_reports(sort: str = "created", user: User = Depends(current_user), db: Session = Depends(session)):
    column = SORT_COLUMNS.get(sort)
    if column is None:
        raise HTTPException(status_code=400, detail="unknown sort key")
    rows = db.execute(
        text(f"SELECT id, title FROM reports WHERE org_id = :org ORDER BY {column} LIMIT 100"),
        {"org": user.org_id},
    )
    return [dict(r) for r in rows.mappings()]


@router.get("/{report_id}/file")
def download(report_id: UUID, user: User = Depends(current_user), db: Session = Depends(session)):
    row = owned_report(report_id, user, db)
    path = (STORE / row["file_name"]).resolve()
    if not path.is_relative_to(STORE) or not path.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(path, media_type="application/pdf")


@router.patch("/{report_id}")
def rename(report_id: UUID, body: ReportPatch, user: User = Depends(current_user), db: Session = Depends(session)):
    owned_report(report_id, user, db)
    db.execute(
        text("UPDATE reports SET title = :t WHERE id = :id AND org_id = :org"),
        {"t": body.title, "id": str(report_id), "org": user.org_id},
    )
    db.commit()
    return {"status": "ok"}
