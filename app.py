from dotenv import load_dotenv
load_dotenv()

import os
from urllib.parse import unquote

import httpx
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import Response

# Upstream MarineTraffic base
UPSTREAM_BASE_URL = os.getenv("UPSTREAM_BASE_URL", "https://services.marinetraffic.com/api")

# Your secret MarineTraffic key (KEEP PRIVATE)
UPSTREAM_API_KEY = os.getenv("UPSTREAM_API_KEY", "")

# Keys you give to your clients (comma-separated)
CLIENT_KEYS = set(filter(None, os.getenv("CLIENT_KEYS", "client123").split(",")))

app = FastAPI()


def get_bearer_token(auth_header: str | None) -> str | None:
    """Extract token from 'Authorization: Bearer <token>'."""
    if not auth_header:
        return None
    parts = auth_header.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


@app.api_route("/v1/{endpoint}/{rest_of_path:path}", methods=["GET"])
async def proxy_get(endpoint: str, rest_of_path: str, request: Request):
    # 1) Check client API key
    client_token = get_bearer_token(request.headers.get("Authorization"))
    if not client_token or client_token not in CLIENT_KEYS:
        raise HTTPException(status_code=401, detail="Invalid client API key")

    # 2) Ensure upstream key exists
    if not UPSTREAM_API_KEY:
        raise HTTPException(status_code=500, detail="Upstream key is missing")

    # 3) Decode any URL-encoded characters (so v%3A6 becomes v:6)
    decoded_endpoint = unquote(endpoint).strip("/")
    decoded_rest = unquote(rest_of_path).lstrip("/")

    # 4) MarineTraffic format: /api/<endpoint>/<api_key>/<rest...>
    upstream_url = (
        f"{UPSTREAM_BASE_URL.rstrip('/')}/"
        f"{decoded_endpoint}/"
        f"{UPSTREAM_API_KEY}/"
        f"{decoded_rest}"
    )

    # Debug print (optional)
    print("UPSTREAM URL:", upstream_url)

    # 5) Forward request to upstream
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(upstream_url)

    # 6) Return upstream response
    return Response(
        content=r.content,
        status_code=r.status_code,
        media_type=r.headers.get("content-type", "application/json"),
    )

