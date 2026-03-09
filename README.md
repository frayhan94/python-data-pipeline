# Customer Data Pipeline

A Docker-based data pipeline with three services: Flask mock server, FastAPI ingestion service, and PostgreSQL database.

## Architecture

```
Flask API (JSON) → FastAPI (Ingest) → PostgreSQL → API Response
```

## Prerequisites

- Docker Desktop (running)
- Python 3.10+
- Git
- docker-compose

## Project Structure

```
project-root/
├── docker-compose.yml
├── README.md
├── mock-server/
│   ├── app.py
│   ├── data/customers.json
│   ├── Dockerfile
│   └── requirements.txt
└── pipeline-service/
    ├── main.py
    ├── models/customer.py
    ├── services/ingestion.py
    ├── database.py
    ├── Dockerfile
    └── requirements.txt
```

## Services

### 1. Flask Mock Server (Port 5000)
- Serves customer data from JSON file
- 22 customers with comprehensive data
- Paginated endpoints
- Health check endpoint

**Endpoints:**
- `GET /api/customers?page=1&limit=10` - Paginated customer list
- `GET /api/customers/{id}` - Single customer by ID
- `GET /api/health` - Health check

### 2. FastAPI Pipeline Service (Port 8000)
- Ingests data from Flask to PostgreSQL
- Provides customer query endpoints
- Uses SQLAlchemy for database operations

**Endpoints:**
- `POST /api/ingest` - Ingest all customers from Flask to PostgreSQL
- `GET /api/customers?page=1&limit=10` - Paginated customers from database
- `GET /api/customers/{id}` - Single customer from database
- `GET /api/health` - Health check

### 3. PostgreSQL Database (Port 5432)
- Stores customer data
- Automatic table creation
- Upsert logic for data updates

## Quick Start

1. **Start all services:**
```bash
docker-compose up -d
```

2. **Verify services are running:**
```bash
docker-compose ps
```

3. **Test Flask mock server:**
```bash
curl http://localhost:5000/api/customers?page=1&limit=5
```

4. **Ingest data to PostgreSQL:**
```bash
curl -X POST http://localhost:8000/api/ingest
```

**Expected Response:**
```json
{
  "status": "success",
  "records_processed": 22
}
```

**What this does:**
- Fetches all 22 customers from Flask API (handles pagination automatically)
- Upserts data into PostgreSQL database
- Updates existing records or creates new ones
- Returns success status with count of processed records

5. **Get customers from database:**
```bash
curl http://localhost:8000/api/customers?page=1&limit=5
```

## Testing Commands

### Step-by-Step Testing Guide

**Step 1: Test Flask Mock Server (Port 5001)**
```bash
# Health check - should show 22 customers
curl http://localhost:5001/api/health

# Test pagination - returns 3 customers
curl "http://localhost:5001/api/customers?page=1&limit=3"

# Test single customer
curl http://localhost:5001/api/customers/CUST001

# Test 404 handling
curl http://localhost:5001/api/customers/CUST999
```

**Step 2: Test Data Ingestion**
```bash
# Ingest all data from Flask to PostgreSQL
curl -X POST http://localhost:8000/api/ingest

# Expected response: {"status":"success","records_processed":22}
```

**Step 3: Test FastAPI Database Queries (Port 8000)**
```bash
# Health check
curl http://localhost:8000/api/health

# Get paginated customers from database
curl "http://localhost:8000/api/customers?page=1&limit=3"

# Get single customer from database
curl http://localhost:8000/api/customers/CUST001
```

### Expected Results

✅ **Flask Health**: `{"status": "healthy", "total_customers": 22}`  
✅ **Flask Pagination**: 3 customers with pagination info  
✅ **Ingestion**: `{"status":"success","records_processed":22}`  
✅ **Database Query**: Customers from PostgreSQL with pagination  
✅ **404 Handling**: `{"error": "Customer not found"}`

## Database Schema

**Table: customers**
```sql
customer_id VARCHAR(50) PRIMARY KEY
first_name VARCHAR(100) NOT NULL
last_name VARCHAR(100) NOT NULL
email VARCHAR(255) NOT NULL
phone VARCHAR(20)
address TEXT
date_of_birth DATE
account_balance DECIMAL(15,2)
created_at TIMESTAMP
updated_at TIMESTAMP
```

## Features

- **Pagination Support**: Both Flask and FastAPI support pagination
- **Error Handling**: Comprehensive error handling and 404 responses
- **Health Checks**: All services include health check endpoints
- **Upsert Logic**: FastAPI updates existing records or creates new ones
- **Auto-pagination**: FastAPI automatically handles Flask pagination
- **Docker Health Checks**: Services wait for dependencies to be healthy
- **Data Validation**: Input validation and proper error responses

## Development

### Local Development

1. **Flask Server:**
```bash
cd mock-server
pip install -r requirements.txt
python app.py
```

2. **FastAPI Service:**
```bash
cd pipeline-service
pip install -r requirements.txt
uvicorn main:app --reload
```

### Logs

View logs for all services:
```bash
docker-compose logs -f
```

View logs for specific service:
```bash
docker-compose logs -f mock-server
docker-compose logs -f pipeline-service
docker-compose logs -f postgres
```

### Cleanup

Stop and remove all containers:
```bash
docker-compose down
```

Remove volumes (will delete database data):
```bash
docker-compose down -v
```

## API Response Formats

### Customers List Response
```json
{
  "data": [...],
  "total": 22,
  "page": 1,
  "limit": 10,
  "pages": 3
}
```

### Ingest Response
```json
{
  "status": "success",
  "records_processed": 22,
  "total_fetched": 22
}
```

### Error Response
```json
{
  "error": "Customer not found"
}
```

## Troubleshooting

### Common Issues

1. **Port conflicts**: Ensure ports 5000, 5432, and 8000 are available
2. **Database connection**: Verify PostgreSQL is healthy before starting pipeline service
3. **Service dependencies**: Pipeline service waits for both PostgreSQL and Flask to be healthy

### Check Service Health
```bash
docker-compose ps
docker-compose logs postgres
```

### Rebuild Services
```bash
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```
# python-data-pipeline
