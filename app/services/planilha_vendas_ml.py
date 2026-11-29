"""
Leitura da planilha de vendas exportada pelo Mercado Livre (RF07, RN21).

Este arquivo só LÊ e INTERPRETA a planilha; não grava nada no banco.
Quem grava é o importacao_service.py. Separar as duas coisas deixa cada
parte mais fácil de testar e de explicar.

Como é o relatório do ML (seção 11 do planejamento):
- linhas 1 a 5: cabeçalho do relatório. A linha 4 traz a data em que ele foi
  gerado: "Status das suas vendas em 27 de novembro de 2026, às 09:34 hs.";
- linha 6: nomes das colunas; dados a partir da linha 7;
- não existe coluna de data limite: ela é deduzida do texto do Estado e da
  Descrição do status (função interpretar_situacao). O texto muda conforme a
  forma de envio da conta: "coleta do dia..." (coleta do ML) ou "Para enviar
  no dia..." (Correios). Vendas de qualquer data são importadas; a reserva
  das peças continua só para o próximo dia de coleta (RN34).

Por que as colunas são achadas PELO NOME e não pela posição?
O ML monta o relatório com colunas diferentes dependendo da conta. Na
"CS Peças (Conta 01)", por exemplo, não existe a coluna "Depósito" e surge
outra entre "SKU" e "Forma de entrega"; com posição fixa, "Estado" caía na
coluna errada e o arquivo era rejeitado. Por isso a função mapear_colunas
procura cada nome na linha 6 e guarda em qual coluna ele está.

Nomes repetidos: vale a PRIMEIRA ocorrência, da esquerda para a direita.
- "Estado": o 1º é o status da venda; o 2º é a UF do endereço do comprador
  e NUNCA é lido;
- "Unidades": o 1º é o da venda; os outros são da devolução e da reclamação;
- "Forma de entrega": o 1º é o da venda; o 2º é o da devolução.

Dados de compradores (nome, CPF, endereço) nunca são lidos (regra 8 do
CLAUDE.md, RN52): o código só acessa as colunas dos 8 campos de COLUNAS.
"""
import csv
import io
import re
from datetime import date, datetime, timedelta

import openpyxl

from app.services.erros import ErroNegocio

LINHA_DATA_RELATORIO = 4
LINHA_CABECALHO = 6

# Os 8 campos obrigatórios: campo → nome da coluna na linha 6
COLUNAS = {
    "pedido": "N.º de venda",
    "data_venda": "Data de venda",
    "estado": "Estado",
    "descricao": "Descrição do status",
    "pacote": "Pacote de diversos produtos",
    "unidades": "Unidades",
    "sku": "SKU",
    "forma_entrega": "Forma de entrega",
}

MESES = {
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4, "maio": 5,
    "junho": 6, "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10,
    "novembro": 11, "dezembro": 12,
}

# "26 de novembro de 2026 17:58 hs." (coluna B) ou "... em 27 de novembro de 2026, às 09:34 hs." (linha 4)
RE_DATA_HORA = re.compile(r"(\d{1,2}) de ([a-zç]+) de (\d{4}),?(?: às)? (\d{1,2}):(\d{2})")
# Data de envio no texto do Estado (sem o ano). Depende de como a conta envia:
#   coleta do ML ......... "Para entregar na coleta do dia 17 de novembro"
#   Correios (Conta 01) .. "Para enviar no dia 9 de dezembro"
RE_COLETA_DO_DIA = re.compile(r"(?:coleta do dia|enviar no dia) (\d{1,2}) de ([a-zç]+)")

TAMANHO_MAXIMO = 5 * 1024 * 1024  # 5 MB: um relatório de 90 vendas tem poucos KB


# ===========================================================================
# ABRIR O ARQUIVO
# ===========================================================================
def ler_linhas(conteudo, nome_arquivo):
    """
    Devolve todas as linhas do arquivo como listas de valores, igual para
    .xlsx e .csv. Formato errado ou arquivo corrompido → ErroNegocio.
    """
    if len(conteudo) > TAMANHO_MAXIMO:
        raise ErroNegocio("O arquivo passa de 5 MB. Confira se é o relatório de vendas do ML.")

    nome = (nome_arquivo or "").lower()
    if nome.endswith(".xlsx"):
        try:
            livro = openpyxl.load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
            planilha = livro.worksheets[0]  # o relatório tem uma aba só ("Vendas BR")
            return [list(linha) for linha in planilha.iter_rows(values_only=True)]
        except Exception:
            raise ErroNegocio("Não foi possível abrir a planilha. Confira se o arquivo .xlsx não está corrompido.")

    if nome.endswith(".csv"):
        # O Excel brasileiro salva CSV em latin-1 (cp1252) com ";"; outros programas, em UTF-8 com ","
        try:
            texto = conteudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = conteudo.decode("cp1252", errors="replace")
        separador = ";" if texto.count(";") > texto.count(",") else ","
        return [linha for linha in csv.reader(io.StringIO(texto), delimiter=separador)]

    raise ErroNegocio("Formato não aceito. Envie o relatório do ML em .xlsx ou .csv.")


def texto(linha, indice):
    """
    Valor da coluna como texto (vazio se a linha for mais curta).
    Número inteiro guardado como decimal pelo Excel
    (2000019702599260.0 ou 1.0) vira "2000019702599260" e "1".
    """
    v = linha[indice] if indice < len(linha) else None
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


# ===========================================================================
# ACHAR AS COLUNAS PELO NOME (RN21: falta coluna → rejeita o arquivo inteiro)
# ===========================================================================
def normalizar_nome(nome):
    """' Descrição  do STATUS ' → 'descrição do status' (sem diferença de maiúsculas e espaços)."""
    return " ".join(str(nome or "").split()).lower()


def mapear_colunas(linhas):
    """
    Lê a linha 6 e devolve {campo: índice da coluna} para os 8 campos de COLUNAS.
    Nome repetido → fica a PRIMEIRA coluna (ver o comentário do topo do arquivo).
    Algum campo não encontrado → ErroNegocio listando os nomes que faltam (RN21).
    """
    if len(linhas) < LINHA_CABECALHO:
        raise ErroNegocio("A planilha não tem o cabeçalho do relatório de vendas do ML.")
    cabecalho = linhas[LINHA_CABECALHO - 1]

    # nome da coluna → índice. Percorre da esquerda para a direita e não
    # sobrescreve um nome que já apareceu: assim fica a 1ª ocorrência.
    posicoes = {}
    for indice, nome in enumerate(cabecalho):
        nome = normalizar_nome(nome)
        if nome and nome not in posicoes:
            posicoes[nome] = indice

    indices = {}
    faltando = []
    for campo, nome in COLUNAS.items():
        if normalizar_nome(nome) in posicoes:
            indices[campo] = posicoes[normalizar_nome(nome)]
        else:
            faltando.append(nome)
    if faltando:
        raise ErroNegocio("Planilha rejeitada: coluna obrigatória não encontrada: "
                          + "; ".join(faltando) + ". Use o relatório de vendas exportado do ML, sem alterar as colunas.")
    return indices


def converter_data_hora(texto_data):
    """'26 de novembro de 2026 17:58 hs.' → datetime. None se não reconhecer."""
    achado = RE_DATA_HORA.search((texto_data or "").lower())
    if not achado:
        return None
    dia, mes, ano, hora, minuto = achado.groups()
    if mes not in MESES:
        return None
    try:
        return datetime(int(ano), MESES[mes], int(dia), int(hora), int(minuto))
    except ValueError:  # ex.: 31 de fevereiro
        return None


def data_do_relatorio(linhas):
    """
    Data em que o relatório foi gerado (linha 4). Usada para "amanhã" e atrasadas.
    O texto pode vir com prefixo e espaço duplo ("Vendas  Status das suas vendas
    em 29 de novembro de 2026, às 14:57 hs."): o regex procura a data em
    qualquer ponto do texto, então o que vem antes não atrapalha.
    """
    celula = linhas[LINHA_DATA_RELATORIO - 1][0] if linhas[LINHA_DATA_RELATORIO - 1] else ""
    data_hora = converter_data_hora(str(celula or ""))
    if data_hora is None:
        raise ErroNegocio("Não encontrei a data do relatório na linha 4. "
                          "Use o relatório de vendas exportado do ML, sem alterar as primeiras linhas.")
    return data_hora.date()


# ===========================================================================
# INTERPRETAR A SITUAÇÃO DA VENDA (Estado + Descrição do status)
# ===========================================================================
def deduzir_ano(dia, mes, referencia):
    """
    "17 de novembro" não tem ano. Usa o ano do relatório, a não ser que a data
    fique muito longe dele: relatório de 30/12 com coleta "2 de janeiro" é do
    ano seguinte. Devolve None se a data não existir.
    """
    for ano in (referencia.year, referencia.year + 1, referencia.year - 1):
        try:
            candidata = date(ano, mes, dia)
        except ValueError:
            return None
        if abs((candidata - referencia).days) <= 180:
            return candidata
    return None


def interpretar_situacao(estado, descricao, forma_entrega, data_relatorio):
    """
    Decide o que fazer com a linha. Devolve uma tupla (acao, valor):
        ("importar", data_limite)  → venda a enviar pela loja
        ("cancelar", None)         → venda cancelada no ML
        ("ignorar", motivo)        → não interessa ao Hibrix
    """
    estado_min = estado.lower()
    tudo = f"{estado} {descricao}".lower()

    if "cancelad" in estado_min:
        return "cancelar", None

    # Full: o ML envia do centro de distribuição dele; a peça não sai da loja
    if "full" in forma_entrega.lower():
        return "ignorar", "venda Full: o envio sai do centro de distribuição do ML, não da loja"

    achado = RE_COLETA_DO_DIA.search(tudo)
    if achado and achado.group(2) in MESES:
        data_limite = deduzir_ano(int(achado.group(1)), MESES[achado.group(2)], data_relatorio)
        if data_limite:
            return "importar", data_limite

    # "coleta de amanhã" (coleta do ML) ou "Para enviar amanhã" (Correios)
    if any(t in tudo for t in ("coleta de amanhã", "coleta de amanha", "enviar amanhã", "enviar amanha")):
        return "importar", data_relatorio + timedelta(days=1)

    if "coleta de hoje" in tudo or "enviar hoje" in tudo:
        return "importar", data_relatorio

    # "O pacote não estava pronto quando a coleta passou... entregue na próxima coleta"
    # A coleta prevista já passou: a venda está atrasada e vai no próximo envio.
    if "próxima coleta" in tudo or "proxima coleta" in tudo:
        return "importar", data_relatorio

    motivo = f"situação não reconhecida (\"{estado}\")" if estado else "sem Estado"
    return "ignorar", motivo


# ===========================================================================
# FUNÇÃO PRINCIPAL
# ===========================================================================
def ler_planilha_vendas(conteudo, nome_arquivo):
    """
    Devolve (data_do_relatorio, linhas_lidas). Cada linha lida é um dicionário:
        numero_linha, pedido (texto), data_venda (texto), unidades, sku,
        pacote (True/False), acao, data_limite, motivo
    A validação de cada campo (número, SKU, quantidade) é feita no service,
    que também precisa do banco para conferir pedidos repetidos (RN06).
    """
    linhas = ler_linhas(conteudo, nome_arquivo)
    col = mapear_colunas(linhas)  # {campo: índice}; só estas colunas são lidas (RN52)
    data_relatorio = data_do_relatorio(linhas)

    lidas = []
    for numero, linha in enumerate(linhas[LINHA_CABECALHO:], start=LINHA_CABECALHO + 1):
        if not any(v not in (None, "") for v in linha):
            continue  # linha totalmente vazia (fim da planilha)
        acao, resultado = interpretar_situacao(
            texto(linha, col["estado"]), texto(linha, col["descricao"]),
            texto(linha, col["forma_entrega"]), data_relatorio)
        lidas.append({
            "numero_linha": numero,
            "pedido": texto(linha, col["pedido"]),
            "data_venda": texto(linha, col["data_venda"]),
            "unidades": texto(linha, col["unidades"]),
            "sku": texto(linha, col["sku"]),
            "pacote": texto(linha, col["pacote"]).lower() == "sim",
            "acao": acao,
            "data_limite": resultado if acao == "importar" else None,
            "motivo": resultado if acao == "ignorar" else None,
        })
    return data_relatorio, lidas
