import httpx
from datetime import datetime
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from models.customer import Customer
from database import get_db

class IngestionService:
    def __init__(self):
        self.flask_base_url = "http://mock-server:5000/api"
    
    async def fetch_all_customers(self) -> List[Dict[str, Any]]:
        """Fetch all customers from Flask API with pagination"""
        all_customers = []
        page = 1
        limit = 100  # Fetch in batches of 100
        
        async with httpx.AsyncClient() as client:
            while True:
                try:
                    response = await client.get(
                        f"{self.flask_base_url}/customers",
                        params={"page": page, "limit": limit},
                        timeout=30.0
                    )
                    response.raise_for_status()
                    
                    data = response.json()
                    customers_batch = data.get('data', [])
                    
                    if not customers_batch:
                        break
                    
                    all_customers.extend(customers_batch)
                    
                    # Check if we've got all data
                    total = data.get('total', 0)
                    if len(all_customers) >= total:
                        break
                    
                    page += 1
                    
                except httpx.HTTPError as e:
                    print(f"HTTP error fetching customers: {e}")
                    raise
                except Exception as e:
                    print(f"Error fetching customers: {e}")
                    raise
        
        return all_customers
    
    def ingest_customers_to_db(self, customers_data: List[Dict[str, Any]], db: Session) -> int:
        """Ingest customers into PostgreSQL using upsert logic"""
        records_processed = 0
        
        for customer_data in customers_data:
            try:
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
                
            except Exception as e:
                print(f"Error processing customer {customer_data.get('customer_id')}: {e}")
                continue
        
        try:
            db.commit()
        except Exception as e:
            db.rollback()
            print(f"Error committing to database: {e}")
            raise
        
        return records_processed
    
    async def ingest_all_data(self) -> Dict[str, Any]:
        """Main ingestion method"""
        try:
            # Fetch all customers from Flask API
            customers_data = await self.fetch_all_customers()
            
            # Get database session
            db = next(get_db())
            
            try:
                # Ingest data to database
                records_processed = self.ingest_customers_to_db(customers_data, db)
                
                return {
                    "status": "success",
                    "records_processed": records_processed,
                    "total_fetched": len(customers_data)
                }
            finally:
                db.close()
                
        except Exception as e:
            return {
                "status": "error",
                "message": str(e),
                "records_processed": 0
            }
