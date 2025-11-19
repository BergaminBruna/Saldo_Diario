import pandas as pd
import os

def autenticacao_google():
    import gspread
    from oauth2client.service_account import ServiceAccountCredentials
    arquivo = os.getenv("ARQUIVO")

    # Escopos das APIs do Google Sheets e Drive
    escopos = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]

    credencial = ServiceAccountCredentials.from_json_keyfile_name(
        filename=arquivo,
        scopes=escopos
    )

    client = gspread.authorize(credencial)
    return client


def base_mpi_carteiras():
    client = autenticacao_google()
    key = os.getenv("GOOGLE_KEY")
    planilha = client.open_by_key(key)
    aba = planilha.worksheet('Base MPI')
    valores = aba.get_all_values()
    cabecalho = valores[0]
    linhas = valores[1:]

    colunas_filtro = [
        "Nome completo/Razão Social do cliente:", "Número da Conta:", "Carteira:",
        "Obs. Backoffice", "Fundo Caixa",
        "Corretora:", "Endereço de e-mail", "Base", "Escritório", "Situação"
    ]

    indices = [cabecalho.index(col) for col in colunas_filtro]

    dados_filtrados = [
        [linha[i] for i in indices]
        for linha in valores[1:] if len(linha) >= max(indices) + 1
    ]
    return dados_filtrados

def escritorios_indep():
    client = autenticacao_google()
    key = os.getenv("GOOGLE_KEY")
    planilha = client.open_by_key(key)
    aba = planilha.worksheet('Consultores')
    valores = aba.get_all_values()
    cabecalho = valores[0]

    colunas_filtro = [
        "Escritório", "Planilha Padrão"
    ]

    indices = [cabecalho.index(col) for col in colunas_filtro]
    dados_filtrados = [
        [linha[i] for i in indices]
        for linha in valores[1:] if len(linha) >= max(indices) + 1
    ]

    colunas = ["Escritório", "Planilha Padrão"]
    df = pd.DataFrame(dados_filtrados, columns=colunas)

    linhas = df[df["Planilha Padrão"] == "Não enviar"].index
    df.drop(linhas, inplace=True)

    lista_escritorios = []
    for escritorio in df['Escritório']:
        lista_escritorios.append(escritorio)

    return lista_escritorios

