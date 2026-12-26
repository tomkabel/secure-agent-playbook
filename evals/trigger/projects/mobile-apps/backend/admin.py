from fastapi import APIRouter, Depends
from .store import db, current_user

router = APIRouter()


@router.get("/users")
def users(user=Depends(current_user)):
    return db.users.all()


@router.post("/users/{user_id}/lock")
def lock(user_id: int, user=Depends(current_user)):
    db.users.lock(user_id)
    return {"ok": True}
