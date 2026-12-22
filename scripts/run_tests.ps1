$ErrorActionPreference = "Stop"
python -m ruff check .
python -m pytest --cov=stockmaster --cov-report=term-missing
python scripts/count_loc.py
