from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import List, Dict, Any
import uvicorn
import httpx
from datetime import datetime
import os
from dotenv import load_dotenv
import psycopg2
from sqlalchemy import create_engine, Column, String, Text, Date, DateTime, Numeric
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Load environment
load_dotenv()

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

app = FastAPI(title="Customer Data Pipeline", version="1.0.0")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def create_tables():
    Base.metadata.create_all(bind=engine)

@app.on_event("startup")
async def startup_event():
    create_tables()

@app.get("/")
async def root():
    return {"message": "Customer Data Pipeline API", "version": "1.0.0"}

@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "pipeline-service"
    }

@app.post("/api/ingest")
async def ingest_data():
    """Ingest all customer data from Flask API to PostgreSQL"""
    try:
        # Fetch all customers from Flask
        all_customers = []
        page = 1
        limit = 100
        
        async with httpx.AsyncClient() as client:
            while True:
                response = await client.get(
                    f"http://mock-server:5000/api/customers",
                    params={"page": page, "limit": limit},
                    timeout=30.0
                )
                response.raise_for_status()
                
                data = response.json()
                customers_batch = data.get('data', [])
                
                if not customers_batch:
                    break
                
                all_customers.extend(customers_batch)
                
                total = data.get('total', 0)
                if len(all_customers) >= total:
                    break
                
                page += 1
        
        # Store in database
        db = SessionLocal()
        records_processed = 0
        
        try:
            for customer_data in all_customers:
                # Parse dates
                created_at = None
                if customer_data.get('created_at'):
                    created_at = datetime.fromisoformat(customer_data['created_at'].replace('Z', '+00:00'))
                
                date_of_birth = None
                if customer_data.get('date_of_birth'):
                    date_of_birth = datetime.strptime(customer_data['date_of_birth'], '%Y-%m-%d').date()
                
                # Check if customer exists
                existing_customer = db.query(Customer).filter(
                    Customer.customer_id == customer_data['customer_id']
                ).first()
                
                if existing_customer:
                    # Update existing customer
                    existing_customer.first_name = customer_data['first_name']
                    existing_customer.last_name = customer_data['last_name']
                    existing_customer.email = customer_data['email']
                    existing_customer.phone = customer_data.get('phone')
                    existing_customer.address = customer_data.get('address')
                    existing_customer.date_of_birth = date_of_birth
                    existing_customer.account_balance = customer_data.get('account_balance')
                    existing_customer.created_at = created_at
                else:
                    # Create new customer
                    new_customer = Customer(
                        customer_id=customer_data['customer_id'],
                        first_name=customer_data['first_name'],
                        last_name=customer_data['last_name'],
                        email=customer_data['email'],
                        phone=customer_data.get('phone'),
                        address=customer_data.get('address'),
                        date_of_birth=date_of_birth,
                        account_balance=customer_data.get('account_balance'),
                        created_at=created_at
                    )
                    db.add(new_customer)
                
                records_processed += 1
            
            db.commit()
            
        finally:
            db.close()
        
        return {
            "status": "success",
            "records_processed": records_processed,
            "total_fetched": len(all_customers)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")

@app.get("/api/customers")
async def get_customers(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Get paginated list of customers from database"""
    try:
        offset = (page - 1) * limit
        
        customers = db.query(Customer).offset(offset).limit(limit).all()
        total = db.query(Customer).count()
        
        customers_data = []
        for customer in customers:
            customers_data.append({
                "customer_id": customer.customer_id,
                "first_name": customer.first_name,
                "last_name": customer.last_name,
                "email": customer.email,
                "phone": customer.phone,
                "address": customer.address,
                "date_of_birth": customer.date_of_birth.isoformat() if customer.date_of_birth else None,
                "account_balance": float(customer.account_balance) if customer.account_balance else None,
                "created_at": customer.created_at.isoformat() if customer.created_at else None
            })
        
        return {
            "data": customers_data,
            "total": total,
            "page": page,
            "limit": limit,
            "pages": (total + limit - 1) // limit
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch customers: {str(e)}")

@app.get("/api/customers/{customer_id}")
async def get_customer(customer_id: str, db: Session = Depends(get_db)):
    """Get single customer by ID"""
    try:
        customer = db.query(Customer).filter(Customer.customer_id == customer_id).first()
        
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
            "created_at": customer.created_at.isoformat() if customer.created_at else None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch customer: {str(e)}")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
