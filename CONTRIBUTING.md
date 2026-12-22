# Contributing to StockMaster

## Branching & Pull Request Workflow

1. Create a dedicated branch from `main` (`feature/...`, `bugfix/...`, `refactor/...`, `testing/...`, `docs/...`, `security/...`).
2. Implement focused, well-typed changes with docstrings.
3. Add or update tests in `tests/`.
4. Run quality checks before committing:
   ```bash
   python -m ruff check .
   python -m pytest
   ```
5. Push your branch and open a Pull Request against `main` with a clear description.
