from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import create_engine, Column, String, Text, Date, DateTime, Numeric
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from typing import List, Dict, Any
from datetime import datetime
import uvicorn
import httpx
import os

# Database setup
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:password@postgres:5432/customer_db")
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# Customer model
class Customer(Base):
    __tablename__ = "customers"

    customer_id = Column(String(50), primary_key=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(255), nullable=False)
    phone = Column(String(20))
    address = Column(Text)
    date_of_birth = Column(Date)
    account_balance = Column(Numeric(15, 2))
    created_at = Column(DateTime)


# FastAPI app
app = FastAPI(title="Customer Data Pipeline", version="1.0.0")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.on_event("startup")
async def startup_event():
    Base.metadata.create_all(bind=engine)


@app.get("/")
async def root():
    return {"message": "Customer Data Pipeline API", "version": "1.0.0"}


@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "service": "pipeline-service"}


@app.post("/api/ingest")
async def ingest_data():
    """Fetch all data from Flask (handle pagination), upsert into PostgreSQL"""
    try:
        all_customers = []
        page = 1
        limit = 100

        async with httpx.AsyncClient() as client:
            while True:
                response = await client.get(
                    "http://mock-server:5000/api/customers",
                    params={"page": page, "limit": limit},
                    timeout=30.0,
                )
                response.raise_for_status()

                data = response.json()
                customers_batch = data.get("data", [])

                if not customers_batch:
                    break

                all_customers.extend(customers_batch)

                total = data.get("total", 0)
                if len(all_customers) >= total:
                    break

                page += 1

        db = SessionLocal()
        records_processed = 0

        try:
            for c in all_customers:
                created_at = None
                if c.get("created_at"):
                    created_at = datetime.fromisoformat(
                        c["created_at"].replace("Z", "+00:00")
                    )

                date_of_birth = None
                if c.get("date_of_birth"):
                    date_of_birth = datetime.strptime(
                        c["date_of_birth"], "%Y-%m-%d"
                    ).date()

                existing = (
                    db.query(Customer)
                    .filter(Customer.customer_id == c["customer_id"])
                    .first()
                )

                if existing:
                    existing.first_name = c["first_name"]
                    existing.last_name = c["last_name"]
                    existing.email = c["email"]
                    existing.phone = c.get("phone")
                    existing.address = c.get("address")
                    existing.date_of_birth = date_of_birth
                    existing.account_balance = c.get("account_balance")
                    existing.created_at = created_at
                else:
                    db.add(
                        Customer(
                            customer_id=c["customer_id"],
                            first_name=c["first_name"],
                            last_name=c["last_name"],
                            email=c["email"],
                            phone=c.get("phone"),
                            address=c.get("address"),
                            date_of_birth=date_of_birth,
                            account_balance=c.get("account_balance"),
                            created_at=created_at,
                        )
                    )

                records_processed += 1

            db.commit()
        finally:
            db.close()

        return {
            "status": "success",
            "records_processed": records_processed,
        }

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Ingestion failed: {str(e)}"
        )


@app.get("/api/customers")
async def get_customers(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Query params: page, limit. Return paginated results from database"""
    try:
        offset = (page - 1) * limit
        customers = db.query(Customer).offset(offset).limit(limit).all()
        total = db.query(Customer).count()

        customers_data = []
        for c in customers:
            customers_data.append(
                {
                    "customer_id": c.customer_id,
                    "first_name": c.first_name,
                    "last_name": c.last_name,
                    "email": c.email,
                    "phone": c.phone,
                    "address": c.address,
                    "date_of_birth": c.date_of_birth.isoformat() if c.date_of_birth else None,
                    "account_balance": float(c.account_balance) if c.account_balance else None,
                    "created_at": c.created_at.isoformat() if c.created_at else None,
                }
            )

        return {
            "data": customers_data,
            "total": total,
            "page": page,
            "limit": limit,
            "pages": (total + limit - 1) // limit,
        }

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to fetch customers: {str(e)}"
        )


@app.get("/api/customers/{customer_id}")
async def get_customer(customer_id: str, db: Session = Depends(get_db)):
    """Return single customer or 404"""
    try:
        customer = (
            db.query(Customer)
            .filter(Customer.customer_id == customer_id)
            .first()
        )

        if customer is None:
            raise HTTPException(status_code=404, detail="Customer not found")

        return {
            "customer_id": customer.customer_id,
            "first_name": customer.first_name,
            "last_name": customer.last_name,
            "email": customer.email,
            "phone": customer.phone,
            "address": customer.address,
            "date_of_birth": customer.date_of_birth.isoformat() if customer.date_of_birth else None,
            "account_balance": float(customer.account_balance) if customer.account_balance else None,
            "created_at": customer.created_at.isoformat() if customer.created_at else None,
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to fetch customer: {str(e)}"
        )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
