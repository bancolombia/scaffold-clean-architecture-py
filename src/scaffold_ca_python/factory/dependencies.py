"""Pinned dependency specifiers injected by scaffold factories."""

from __future__ import annotations

FASTAPI_STANDARD = "fastapi[standard]~=0.141.1"
UVICORN_STANDARD = "uvicorn[standard]~=0.53.0"
WIREUP = "wireup~=2.13.0"
PYDANTIC_SETTINGS = "pydantic-settings~=2.15.0"
MCP = "mcp~=1.30.0"  # ~=1.30.0 caps below 2.0; templates target the 1.x FastMCP API
STARLETTE = "starlette~=1.6.0"
HTTPX = "httpx~=0.28.1"
RESPX = "respx~=0.23.1"
# Starlette's TestClient deprecates httpx in favor of httpx2; test group of entry points only.
HTTPX2 = "httpx2~=2.17.0"
BOTO3 = "boto3~=1.43.98"
A2A_SDK_HTTP_SERVER = "a2a-sdk[http-server]~=1.1.4"
SQLALCHEMY = "sqlalchemy[asyncio]~=2.1.8"
AIOSQLITE = "aiosqlite~=0.22.1"
PSYCOPG_BINARY = "psycopg[binary]~=3.3.9"
# Separate requirement, not the [pool] extra: dependency dedupe ignores extras, so an existing
# psycopg[binary] entry would silently swallow psycopg[binary,pool].
PSYCOPG_POOL = "psycopg-pool~=3.3.3"
MYPY = "mypy~=1.16.1"

RESTAPI_RUNTIME = (FASTAPI_STANDARD, UVICORN_STANDARD, WIREUP, PYDANTIC_SETTINGS)
MCP_RUNTIME = (MCP, UVICORN_STANDARD, STARLETTE, WIREUP, PYDANTIC_SETTINGS)
A2A_RUNTIME = (A2A_SDK_HTTP_SERVER, STARLETTE, UVICORN_STANDARD, WIREUP, PYDANTIC_SETTINGS)
