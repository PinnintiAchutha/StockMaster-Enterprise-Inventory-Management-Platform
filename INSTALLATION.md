# StockMaster Installation Guide

## Prerequisites

- Python 3.12+
- Git
- (Optional) Docker & Docker Compose

## Local Installation (Windows / Linux / macOS)

```bash
git clone https://github.com/PinnintiAchutha/StockMaster-Enterprise-Inventory-Management-Platform.git
cd StockMaster-Enterprise-Inventory-Management-Platform

python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

## Initialize Database & Seed Sample Data

```bash
python scripts/init_db.py
python scripts/seed_data.py
```

Default local credentials:
- **Username**: `admin`
- **Password**: `Admin@12345`

## Run Backend & Frontend

```bash
# Terminal 1: FastAPI Backend
uvicorn stockmaster.api.app:app --reload --port 8000

# Terminal 2: Streamlit Enterprise UI
streamlit run stockmaster/frontend/app.py --server.port 8501
```

## Docker Deployment

```bash
docker compose up --build
```
