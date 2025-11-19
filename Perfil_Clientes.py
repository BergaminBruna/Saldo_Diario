import pandas as pd
import re
import numpy as np
import GoogleApi as gapi

def perfil_clientes_mpi():
    base_mpi = gapi.base_mpi_carteiras()
    colunas  = [
        "Cliente", "Conta", "Carteira","Observação", "Fundo Caixa",
        "Instituição", "Consultor", "Base", "Escritório", "Situação"
    ]

    df = pd.DataFrame(base_mpi, columns=colunas)

    clientes_n_ativos = df[df["Situação"] != "Ativo"].index
    df.drop(clientes_n_ativos, inplace=True)

    df['Cliente'] = df['Cliente'].replace(r'^\s*$', np.nan, regex=True)
    df.dropna(subset=['Cliente'],inplace=True)

    escritorio_sem_bko = gapi.escritorios_indep()
    for escritorio in escritorio_sem_bko:
        linhas = df[df['Escritório'] == escritorio].index
        df.drop(linhas, inplace=True)

    carteira_sem_bko = ['GBI Segurança', 'Consolidação', 'Personalizada Temporária - Ativos Ilíquidos']
    for carteira in carteira_sem_bko:
        linhas = df[df['Carteira'] == carteira].index
        df.drop(linhas, inplace=True)

    df['Carteira'] = [trata_nomes_carteiras(nome) for nome in df['Carteira']]
    df.drop(df[(df["Base"] == "B2B") & (df["Carteira"] == "Personalizada")].index, inplace=True)

    df['Consultor'] = [tratar_nome_consultor(nome) for nome in df['Consultor']]

    df = df[["Conta", "Cliente", "Instituição", "Carteira", "Consultor", "Observação", "Escritório"]]
    return df


def tratar_nome_consultor(name):
    if name is None:
        return name
    s = str(name).strip()
    s = s.replace('@meupatrimonio.com', '')
    s = s.replace('.', ' ')
    s = s.title()
    return s.strip()


def trata_nomes_carteiras(name):
    if name is None:
        return name
    s = str(name).strip()
    s = re.sub(r'(?i)^\s*GBI\b[\s\-\:]*', '', s)
    if re.match(r'(?i)^\s*Personalizada', s):
        return "Personalizada"
    return s.strip()


def mpi_clientes_xp(df_clientes):
    df_xp = df_clientes.copy()
    linhas = df_xp[df_xp['Instituição'] != "XP"].index
    df_xp.drop(linhas,inplace=True)
    return df_xp


def mpi_clientes_btg(df_clientes):
    df_btg = df_clientes.copy()
    linhas = df_btg[df_btg['Instituição'] != "BTG"].index
    df_btg.drop(linhas, inplace=True)
    df_btg['Conta'] = df_btg['Conta'].astype(str).str.zfill(9)
    return df_btg


