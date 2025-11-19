import asyncio
import aiohttp
import random
import time
import uuid
from typing import Optional, Any, Dict, List

import pandas as pd
import BTGApi

API_BASE_BTG = "https://api.btgpactual.com/iaas-api-position/api/v1/position"

def get_in(d, path, default=None):
    if isinstance(path, str):
        path = (path,)
    cur = d
    for p in path:
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        else:
            return default
    if isinstance(cur, str):
        try:
            return float(cur)
        except Exception:
            return default
    return cur


def procura_market(lista, chave, market, padrao=None):
    if not isinstance(lista, list):
        return padrao
    for dicionario in lista:
        if isinstance(dicionario, dict) and dicionario.get(chave) == market:
            return dicionario
    return padrao


class TokenManager:
    def __init__(self):
        self._token = BTGApi.autenticacaobtg()
        self._ts = time.time()

    @property
    def token(self) -> str:
        return self._token

    def refresh(self):
        self._token = BTGApi.autenticacaobtg()
        self._ts = time.time()


async def fetch_posicao(
    session: aiohttp.ClientSession,
    tm: TokenManager,
    conta: str,
    max_retries: int = 3,
    base_backoff: float = 0.8,
) -> Dict[str, Any]:
    url = f"{API_BASE_BTG}/{conta}"
    attempt = 0
    t0 = time.time()

    while attempt < max_retries:
        attempt += 1
        refreshed_this_attempt = False
        try:
            headers = {
                "x-id-partner-request": str(uuid.uuid4()),
                "access_token": tm.token,
                "Accept": "application/json",
            }
            async with session.get(url, headers=headers) as resp:
                status = resp.status
                if status == 200:
                    data = await resp.json()
                    return {
                        "Conta": conta,
                        "ok": True,
                        "status": 200,
                        "data": data,
                        "tentativas": attempt,
                        "latency_ms": int((time.time() - t0) * 1000),
                    }

                if status == 401 and not refreshed_this_attempt:
                    tm.refresh()
                    refreshed_this_attempt = True
                    await asyncio.sleep(random.uniform(0.05, 0.15))
                    continue

                if status in (429, 500, 502, 503, 504):
                    wait = base_backoff * (2 ** (attempt - 1)) + random.uniform(0, 0.3)
                    await asyncio.sleep(wait)
                    continue

                txt = await resp.text()
                return {
                    "Conta": conta,
                    "ok": False,
                    "status": status,
                    "error": f"HTTP {status}: {txt[:500]}",
                    "tentativas": attempt,
                    "latency_ms": int((time.time() - t0) * 1000),
                }

        except (
            aiohttp.ClientConnectionError,
            aiohttp.ClientPayloadError,
            aiohttp.ServerDisconnectedError,
            asyncio.TimeoutError,
        ) as e:
            if attempt < max_retries:
                wait = base_backoff * (2 ** (attempt - 1)) + random.uniform(0, 0.3)
                await asyncio.sleep(wait)
                continue
            return {
                "Conta": conta,
                "ok": False,
                "status": None,
                "error": f"network/timeout: {type(e).__name__}: {str(e)[:200]}",
                "tentativas": attempt,
                "latency_ms": int((time.time() - t0) * 1000),
            }

    return {
        "Conta": conta,
        "ok": False,
        "status": None,
        "error": "max_retries_exceeded",
        "tentativas": attempt,
        "latency_ms": int((time.time() - t0) * 1000),
    }


async def fetch_posicaoDiaria_async(
    tm: TokenManager,
    contas: List[str],
    max_concurrency: int = 8,
) -> List[Dict[str, Any]]:
    timeout = aiohttp.ClientTimeout(total=40)
    connector = aiohttp.TCPConnector(limit=max_concurrency)
    sem = asyncio.Semaphore(max_concurrency)

    async with aiohttp.ClientSession(timeout=timeout, connector=connector) as session:
        async def guarded(c: str):
            async with sem:
                return await fetch_posicao(session, tm, c)

        tasks = [guarded(c) for c in contas]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        norm_results: List[Dict[str, Any]] = []
        for c, r in zip(contas, results):
            if isinstance(r, Exception):
                norm_results.append({
                    "Conta": c,
                    "ok": False,
                    "status": None,
                    "error": f"exception: {type(r).__name__}: {str(r)[:200]}",
                    "tentativas": 0,
                    "latency_ms": None,
                })
            else:
                norm_results.append(r)
        return norm_results



def tratando_saldo(item: Dict[str, Any]) -> Dict[str, Any]:
    out = {
        "Conta": item.get("Conta"),
        "ok": item.get("ok", False),
        "http_status": item.get("status"),
        "error": item.get("error"),
        "tentativas": item.get("tentativas"),
        "latency_ms": item.get("latency_ms"),
        "Saldo Disponível": None,
        "Saldo Projetado": None,
        "Valor Projetado": None,
        "Patrimônio Total": None,
    }

    if item.get("ok") and isinstance(item.get("data"), dict):
        data = item["data"]
        patrimonio = get_in(data, "TotalAmmount", None)
        summary = get_in(data, "SummaryAccounts", [])
        conta_corrente = procura_market(summary, "MarketName", "Conta Corrente", {})
        valor_transito = procura_market(summary, "MarketName", "Valores em Trânsito", {})

        saldo_disponivel = get_in(conta_corrente, "EndPositionValue", 0.0)
        valor_projetado = get_in(valor_transito, "EndPositionValue", 0.0)
        saldo_projetado = (saldo_disponivel or 0.0) + (valor_projetado or 0.0)

        out.update({
            "Saldo Disponível": saldo_disponivel,
            "Saldo Projetado": saldo_projetado,
            "Valor Projetado": valor_projetado,
            "Patrimônio Total": patrimonio,
        })

    return out


def saldo_d0_btg(df_clientesBTG: pd.DataFrame) -> pd.DataFrame:
    contas = (
        df_clientesBTG["Conta"]
        .dropna()
        .map(lambda x: str(x).strip())
        .replace({"": None})
        .dropna()
        .drop_duplicates()
        .tolist()
    )

    tm = TokenManager()
    results = asyncio.run(
        fetch_posicaoDiaria_async(tm, contas, max_concurrency=8)
    )

    linhas = [tratando_saldo(r) for r in results]
    df = pd.DataFrame(linhas)

    to_numeric = [
        "Saldo Disponível",
        "Saldo Projetado",
        "Valor Projetado",
        "Patrimônio Total",
    ]
    for col in to_numeric:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if {"ok", "Conta"}.issubset(df.columns):
        df = df.sort_values(["ok", "Conta"], ascending=[False, True]).reset_index(drop=True)

    return df






