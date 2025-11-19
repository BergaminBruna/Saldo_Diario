import requests
import os


def autenticacaoXP():
    urlBase = "https://login.microsoftonline.com/cf56e405-d2b0-4266-b210-aa04636b6161/oauth2/v2.0/token"

    client_id = os.getenv("XP_CLIENT_ID")
    client_secret = os.getenv("XP_CLIENT_SECRET")

    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials",
        "scope": "api://xpcorretora.onmicrosoft.com/api-ws-assets-query-external-prd/.default"
    }
    token_response = requests.post(urlBase, data=data)
    token = token_response.json()["access_token"]
    return token



