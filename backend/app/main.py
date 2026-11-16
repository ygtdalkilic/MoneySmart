from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.alerts import router as alerts_router
from app.auth import router as auth_router
from app.bills import router as bills_router
from app.budgets import router as budgets_router
from app.config import get_settings
from app.database import get_db
from app.http_security import SecurityHeadersMiddleware
from app.imports import router as imports_router
from app.saving_goals import router as saving_goals_router
from app.transactions import router as transactions_router
from app.spending_summary import router as spending_summary_router
from app.reports import router as reports_router

app = FastAPI(title="MoneySmart API")

# Security headers on every response. Added before CORS so it wraps outside
# it and the headers are present on preflight replies too.
app.add_middleware(SecurityHeadersMiddleware)

# Lets the hosted frontend call the hosted backend from the browser (see
# docs/deployment-tryout.md). Off unless CORS_ORIGINS is set. The login token
# travels in the Authorization header, not a cookie, so no credentials mode.
# Content-Disposition is exposed so the CSV export keeps its file name.
cors_origins = get_settings().cors_origin_list

if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
    )

# Register, login, current user. Every other router requires a signed-in user.
app.include_router(auth_router)

# Register Saving Goals routes
app.include_router(saving_goals_router)

# Register Budgets routes
app.include_router(budgets_router)

# Register Bills routes (recurring payments, MS-097)
app.include_router(bills_router)

# Register Alerts (what needs attention right now, MS-101)
app.include_router(alerts_router)

# Register Transactions routes
app.include_router(transactions_router)

app.include_router(spending_summary_router)

# Register the CSV/Excel import (POST /transactions/import)
app.include_router(imports_router)

app.include_router(reports_router)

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
