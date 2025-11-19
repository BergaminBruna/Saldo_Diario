import os
import uuid
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv
from urllib.parse import parse_qs

load_dotenv()

BTG_AUTH_URL = "https://api.btgpactual.com/iaas-auth/api/v1/authorization/oauth2/accesstoken"

def autenticacaobtg(timeout=15):
    client_id = os.getenv("BTG_CLIENT_ID")
    client_secret = os.getenv("BTG_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise ValueError("Faltam BTG_CLIENT_ID/BTG_CLIENT_SECRET no .env")

    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "x-id-partner-request": str(uuid.uuid4()),
    }

    data = {"grant_type": "client_credentials"}

    resp = requests.post(
        BTG_AUTH_URL,
        headers=headers,
        data=data,
        auth=HTTPBasicAuth(client_id, client_secret),
        timeout=timeout,
    )

    body = resp.text or ""
    if body:
        parsed = parse_qs(body)
        at_list = parsed.get("access_token")
        if at_list and len(at_list) > 0:
            return at_list[0]

    token_hdr = resp.headers.get("access_token") or resp.headers.get("Authorization")
    if token_hdr:
        # pode vir "Bearer xxxxx"; se vier, separe
        parts = token_hdr.split()
        return parts[-1] if parts else token_hdr

