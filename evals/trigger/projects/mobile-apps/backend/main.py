from fastapi import Depends, FastAPI
from .store import db, current_user
from .admin import router as admin_router

app = FastAPI()
app.include_router(admin_router, prefix="/admin")


@app.get("/accounts/{account_id}")
def account(account_id: int, user=Depends(current_user)):
    return db.accounts.get(account_id)


@app.get("/accounts/{account_id}/transactions")
def transactions(account_id: int, user=Depends(current_user)):
    return db.transactions.for_account(account_id)
