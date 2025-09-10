import os
import random
from datetime import datetime, timedelta
from typing import Annotated, List

import httpx
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pydantic import BaseModel
import asyncio

KEYCLOAK_URL = os.getenv("KEYCLOAK_URL", '')
KEYCLOAK_REALM = os.getenv("KEYCLOAK_REALM", '')
CLIENT_ID = os.getenv("CLIENT_ID", '')

app = FastAPI()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Report(BaseModel):
    id: int
    title: str
    created_at: str
    data: List[int]


async def get_public_key() -> str:
    """Получение публичного ключа Keycloak."""
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{KEYCLOAK_URL}/protocol/openid-connect/certs")
    r.raise_for_status()
    keys = r.json().get("keys", [])
    if not keys:
        raise ValueError("No public keys found in Keycloak response.")
    print(f'{keys=}')
    key = keys[0]
    return f"-----BEGIN CERTIFICATE-----\n{key['x5c'][0]}\n-----END CERTIFICATE-----"



def check_role(token_data: dict, required_role: str) -> None:
    """Проверка роли пользователя."""
    roles = token_data.get("realm_access", {}).get("roles", [])
    if required_role not in roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"User does not have the required role: {required_role}",
        )

async def validate_token(token: Annotated[str, Depends(oauth2_scheme)]) -> dict:
    """Проверка токена."""
    try:
        public_key = await get_public_key()
        trick_url = KEYCLOAK_URL.replace('keycloak', 'localhost')
    except Exception as e:
        raise RuntimeError(f"Failed to fetch Public Key from Keycloak: {e}")

    try:
        decoded = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            audience=CLIENT_ID,
            issuer=trick_url,
        )
        if "exp" in decoded and datetime.utcnow() >= datetime.utcfromtimestamp(decoded["exp"]):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
        return decoded
    except JWTError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Invalid token: {e}")


@app.get("/reports", response_model=List[Report])
async def get_reports(token_data: Annotated[dict, Depends(validate_token)]):
    check_role(token_data, "prothetic_user")
    await asyncio.sleep(1)
    reports = [
        Report(
            id=i,
            title=f"RN#{i}",
            created_at=(datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d"),
            data=[random.randint(1, 1000) for _ in range(5)]
        )
        for i in range(1, 4)
    ]
    return reports
