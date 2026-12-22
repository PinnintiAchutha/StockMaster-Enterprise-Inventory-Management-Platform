"""HTTP client for communicating with the local StockMaster FastAPI backend."""

from __future__ import annotations

import os
from typing import Any

import httpx


class APIClientError(Exception):
    """Raised when the FastAPI backend returns an error response."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


class StockMasterAPIClient:
    """Thin synchronous HTTPX wrapper for StockMaster REST API v1."""

    def __init__(self, base_url: str | None = None, token: str | None = None) -> None:
        self.base_url = (base_url or os.getenv("STOCKMASTER_API_URL", "http://127.0.0.1:8000")).rstrip("/")
        self.token = token

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _handle_response(self, resp: httpx.Response) -> Any:
        if resp.status_code >= 400:
            try:
                detail = resp.json()
                msg = detail.get("message") or detail.get("detail") or resp.text
            except Exception:
                msg = resp.text
            raise APIClientError(resp.status_code, str(msg))
        if resp.status_code == 204 or not resp.content:
            return None
        content_type = resp.headers.get("content-type", "")
        if "application/json" in content_type:
            return resp.json()
        return resp.content

    def get(self, path: str, *, params: dict[str, Any] | None = None) -> Any:
        """Send an authenticated GET request."""
        clean_params = {k: v for k, v in (params or {}).items() if v is not None}
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(f"{self.base_url}/api/v1{path}", headers=self._headers(), params=clean_params)
            return self._handle_response(resp)

    def post(self, path: str, *, json: dict[str, Any] | None = None, files: Any = None) -> Any:
        """Send an authenticated POST request."""
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                f"{self.base_url}/api/v1{path}",
                headers=self._headers(),
                json=json,
                files=files,
            )
            return self._handle_response(resp)

    def patch(self, path: str, *, json: dict[str, Any]) -> Any:
        """Send an authenticated PATCH request."""
        with httpx.Client(timeout=30.0) as client:
            resp = client.patch(f"{self.base_url}/api/v1{path}", headers=self._headers(), json=json)
            return self._handle_response(resp)

    def delete(self, path: str) -> None:
        """Send an authenticated DELETE request."""
        with httpx.Client(timeout=30.0) as client:
            resp = client.delete(f"{self.base_url}/api/v1{path}", headers=self._headers())
            self._handle_response(resp)
