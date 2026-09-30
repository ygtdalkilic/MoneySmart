from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.transactions import router as transactions_router

app = FastAPI(title="MoneySmart API")

# Register Transactions routes
app.include_router(transactions_router)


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
