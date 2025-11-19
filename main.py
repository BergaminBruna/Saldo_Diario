import pandas as pd
import numpy as np

import Perfil_Clientes as perfil
from dotenv import load_dotenv


def df_saldo(df):
    df['Cliente'] = df['Cliente'].replace(r'^\s*$', np.nan, regex=True)
    df.dropna(subset=['Cliente'], inplace=True)

    df["Patrimônio Total"] = pd.to_numeric(df["Patrimônio Total"], errors="coerce")
    df["Saldo Disponível"] = pd.to_numeric(df["Saldo Disponível"], errors="coerce")
    df["Saldo Projetado"] = pd.to_numeric(df["Saldo Projetado"], errors="coerce")

    mask = (
        df["Observação"]
        .fillna("")
        .str.upper()
        .str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("utf-8")
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
        .str.contains(r"\b(?:BKO NAO MOVIMENTA|BACKOFFICE NAO MOVIMENTA|SEM BACKOFFICE|SEM BKO)\b")
    )
    df.drop(df[mask].index, inplace=True)

    linhas = df[df['Patrimônio Total'] < 1000].index
    df.drop(linhas, inplace=True)

    linhas = df[(df["Saldo Disponível"] >= 0) & (df["Saldo Disponível"] < 6000) & (
        ~df["Observação"].str.upper().isin(["APLICAR SALDO", "APLICAR TODO SALDO"]))].index
    df.drop(linhas, inplace=True)

    linhas = df[(df["Saldo Disponível"] >= 0) & (df["Saldo Disponível"] < 1000) & (
        df["Observação"].str.upper().isin(["APLICAR SALDO", "APLICAR TODO SALDO"]))].index
    df.drop(linhas, inplace=True)

    df.drop("Escritório", axis=1)

    df = df[
        ['Conta', 'Cliente', 'Carteira', 'Consultor', 'Instituição',
         'Saldo Disponível', 'Valor Projetado', 'Saldo Projetado', 'Patrimônio Total',
         'Observação']
    ]
    return df

def atualizar_planilha_saldos(df):
    import xlwings as xw
    arquivo = "Saldo.xlsx"
    aba = "Saldo"
    tabela = "Tabela_Saldos"

    wb = xw.Book(arquivo)
    ws = xw.sheets[aba]
    tbl = ws.api.ListObjects(tabela)

    quant_linhas = tbl.ListRows.Count
    if quant_linhas > 0:
        for _ in range(quant_linhas):
            tbl.ListRows(1).Delete()

    ws.range("J2").formula = "=G2/F2"   #Coluna Peso

    ws['A2'].options(index=False, header=False).value = df['Conta']
    ws['B2'].options(index=False, header=False).value = df['Cliente']
    ws['C2'].options(index=False, header=False).value = df['Carteira']
    ws['D2'].options(index=False, header=False).value = df['Consultor']

    ws['E2'].options(index=False, header=False).value = df['Instituição']
    ws['F2'].options(index=False, header=False).value = df['Patrimônio Total']
    ws['G2'].options(index=False, header=False).value = df['Saldo Disponível']
    ws['H2'].options(index=False, header=False).value = df['Valor Projetado']
    ws['I2'].options(index=False, header=False).value = df['Saldo Projetado']
    ws['K2'].options(index=False, header=False).value = df['Observação']

    coluna = tbl.ListColumns("Saldo Disponível")
    if coluna.DataBodyRange is not None:
        xlSortOnValues = 0
        xlDescending = 2
        xlYes = 1

        srt = tbl.Sort
        srt.SortFields.Clear()

        srt.SortFields.Add(Key=coluna.DataBodyRange, SortOn=xlSortOnValues, Order=xlDescending)
        srt.Header = xlYes
        srt.MatchCase = False
        srt.Orientation = 1
        srt.Apply()


def main():
    load_dotenv()

    df_clientes = perfil.perfil_clientes_mpi()

    import XPPosicaoDiaria as xpPosicao
    clientes_xp = perfil.mpi_clientes_xp(df_clientes)
    saldo_xp = xpPosicao.saldo_d0_xp(clientes_xp)
    saldo_xp['Conta'] = saldo_xp['Conta'].astype(str)
    df_xp = pd.merge(saldo_xp, df_clientes, how='left')

    import BTGPosicaoDiaria as btgPosicao
    clientes_btg = perfil.mpi_clientes_btg(df_clientes)
    saldo_btg = btgPosicao.saldo_d0_btg(clientes_btg)
    saldo_btg['Conta'] = saldo_btg['Conta'].astype(int)
    saldo_btg['Conta'] = saldo_btg['Conta'].astype(str)
    df_btg = pd.merge(saldo_btg, df_clientes, how='left')

    df_geral = pd.concat([df_xp, df_btg])
    df_geral = df_geral.reset_index(drop=True)
    df_geral.to_excel("geral.xlsx",index=False)


    df = df_saldo(df_geral)
    atualizar_planilha_saldos(df)

main()