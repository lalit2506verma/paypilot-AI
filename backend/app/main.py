from fastapi import FastAPI, HTTPException
from sqlalchemy.exc import SQLAlchemyError

from backend.app.database import check_database_connection
from backend.app.api.import_routes import router as import_router
from backend.app.api.reconciliation_routes import (
    router as reconciliation_router
)

app = FastAPI(
    title = "PayPilot AI",
    description = "Intelligent Accounts Receivable Agent",
    version = "0.1.0" 
)

app.include_router(import_router)
app.include_router(reconciliation_router)

@app.get("/")
def home():
    return {
        "message": "Welcome to PayPilot AI"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "PayPilot Backend"
    }

@app.get("/health/database")
def databse_health_check():
    try:
        check_database_connection()

        return {
            "datbase": "SQLite",
            "status": "connected"
        }
    
    except SQLAlchemyError:
        raise HTTPException(
            status_code=500, 
            detail="Database connection failed"
        )