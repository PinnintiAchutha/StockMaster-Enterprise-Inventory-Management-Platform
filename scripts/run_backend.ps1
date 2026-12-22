$ErrorActionPreference = "Stop"
python scripts/init_db.py
uvicorn stockmaster.api.app:app --reload --host 127.0.0.1 --port 8000
