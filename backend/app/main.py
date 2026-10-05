from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.budgets import router as budgets_router
from app.database import get_db
from app.saving_goals import router as saving_goals_router
from app.transactions import router as transactions_router
from app.dashboard import router as dashboard_router

app = FastAPI(title="MoneySmart API")

# Register Saving Goals routes
app.include_router(saving_goals_router)

# Register Budgets routes
app.include_router(budgets_router)

# Register Transactions routes
app.include_router(transactions_router)


app.include_router(dashboard_router)

@app.get("/")
def root():
    return {"message": "MoneySmart API is running!"}


@app.get("/health/db")
def health_db(db: Session = Depends(get_db)):
    """Verify the NeonDB connection is live."""
    try:
        version = db.execute(text("SELECT version()")).scalar_one()
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unreachable") from exc
    return {"status": "ok", "version": version}
