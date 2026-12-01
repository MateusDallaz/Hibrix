"""
Gera as planilhas de TESTE da importação de vendas (RF07), com dados
inventados, para a demonstração na homologação.

Por que um script e não uma planilha pronta?
A data limite das vendas é deduzida do texto "coleta do dia..." e da data
do relatório ("Status das suas vendas em ..."). A reserva usa o próximo dia de coleta a partir de
HOJE (RN12). Uma planilha com data fixa ficaria "atrasada" no dia da
apresentação. Rodando o script no dia, as datas ficam sempre corretas.

Como rodar (na pasta raiz do projeto):

    python -m scripts.gerar_planilhas_teste

Gera quatro arquivos em docs/modelos/ (o que cada um demonstra está em
docs/modelos/LEIAME.md):
- vendas-teste-1.xlsx        → primeira importação (vários casos)
- vendas-teste-2.xlsx        → segunda importação (cancelamento e RN06)
- vendas-teste-invalida.xlsx → falta a coluna SKU: rejeitada inteira (RN21)
- vendas-teste-aviso.xlsx    → linha de aviso do ML (tudo desce uma linha)
                               e as situações sem data no texto

Regra 8 do CLAUDE.md: nenhum dado de comprador. As colunas de comprador
(nome, CPF, endereço) existem no cabeçalho, igual ao relatório do ML,
mas ficam vazias. Números de venda e anúncios são inventados.
"""
from datetime import datetime, time, timedelta
from pathlib import Path

import openpyxl

from app.datas import agora
from app.services.coleta_service import proximo_dia_coleta

PASTA = Path("docs/modelos")

# Nomes das 66 colunas do relatório "Vendas" do ML, na ordem (linha 6).
# Há nomes repetidos (Unidades, Forma de entrega...), igual ao original.
CABECALHO = [
    "N.º de venda", "Data de venda", "Depósito", "Estado", "Descrição do status",
    "Pacote de diversos produtos", "Pertence a um kit", "Unidades", "Receita por produtos (BRL)",
    "Receita por acréscimo no preço (pago pelo comprador)", "Taxa de parcelamento equivalente ao acréscimo",
    "Tarifa de venda e impostos (BRL)", "Receita por envio (BRL)", "Tarifas de envio (BRL)",
    "Custo de envio com base nas medidas e peso declarados",
    "Custo por diferenças nas medidas e no peso do pacote", "Descontos e bônus",
    "Cancelamentos e reembolsos (BRL)", "Total (BRL)", "Mês de faturamento das suas tarifas",
    "Pedido de compra", "Venda por publicidade", "SKU", "# de anúncio", "Título do anúncio",
    "Variação", "Preço unitário de venda do anúncio (BRL)", "Tipo de anúncio", "NF-e em anexo",
    "Dados pessoais ou da empresa", "Tipo e número do documento", "Endereço", "Tipo de contribuinte",
    "Inscrição estadual", "Comprador", "Negócio", "CPF", "Endereço", "Cidade", "Estado", "CEP", "País",
    "Forma de entrega", "Data a caminho", "Data de entrega", "Transportador", "Identificador do envio",
    "Número de rastreamento", "URL de acompanhamento", "Unidades", "Forma de entrega", "Data a caminho",
    "Data de entrega", "Transportador", "Número de rastreamento", "URL de acompanhamento",
    "Revisado pelo Mercado Livre", "Data de revisão", "Dinheiro liberado", "Resultado", "Destino",
    "Motivo do resultado", "Unidades", "Reclamação aberta", "Reclamação encerrada", "Em mediação",
]
# Posição (começando em 0) das colunas que o Hibrix lê (planilha_vendas_ml.py)
A, B, D, E, F, G, H, W, X, Y, AQ = 0, 1, 3, 4, 5, 6, 7, 22, 23, 24, 42

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]

# Textos iguais aos do relatório real do ML
PRONTO = "Pronto para coleta"
# No relatório real, a data da coleta vem no próprio Estado ("Para entregar na
# coleta do dia ..."); a descrição é um texto livre (inventado aqui)
PREPARAR = "Prepare o pacote para a coleta. (texto de teste)"
# Situações sem data no texto (planilha_vendas_ml.interpretar_situacao)
NFE = "Informe a NF-e já emitida"
ETIQUETA_IMPRESSA = "Etiqueta impressa"
ETIQUETA_PRONTA = "Etiqueta pronta para impressão"
REAGENDADO = "Envio reagendado"
AVISO_ML = "Não foi possível exibir alguns dados. Por favor, tente criar o Excel de vendas novamente."
CANCELADA = "Venda cancelada. Não envie."
FULL = "Processando no centro de distribuição"
COLETA_ML = "Coleta do Mercado Envios"
ENVIO_FULL = "Mercado Envios Full"
ATRASADA = ("O pacote não estava pronto quando a coleta de 09:10 às 11:10 passou. "
            "Por favor, entregue o pacote na próxima coleta.")


def data_por_extenso(momento):
    """datetime → '27 de novembro de 2026 09:34 hs.' (formato da coluna B)."""
    return f"{momento.day} de {MESES[momento.month - 1]} de {momento.year} {momento:%H:%M} hs."


def coleta_do_dia(dia):
    """'Para entregar na coleta do dia 30 de novembro' (o ML não escreve o ano)."""
    return f"Para entregar na coleta do dia {dia.day} de {MESES[dia.month - 1]}"


def linha(numero, vendida_em, estado, descricao, sku, unidades=1, pacote="Não",
          entrega=COLETA_ML, titulo=""):
    """Uma linha de venda com 66 colunas; as que o Hibrix não lê ficam vazias."""
    valores = [None] * len(CABECALHO)
    valores[A] = str(numero)
    valores[B] = data_por_extenso(vendida_em)
    valores[D] = estado
    valores[E] = descricao
    valores[F] = pacote
    valores[G] = "Não"
    valores[H] = unidades
    valores[W] = sku
    valores[X] = f"MLB{numero % 10**10}"  # número de anúncio inventado
    valores[Y] = titulo
    valores[AQ] = entrega
    return valores


def salvar(nome, momento, linhas, cabecalho=CABECALHO, aviso=False):
    """
    Monta as 5 linhas de cabeçalho do relatório, a linha 6 e os dados.
    aviso=True coloca a linha de aviso do ML antes da data: tudo desce uma linha.
    """
    livro = openpyxl.Workbook()
    aba = livro.active
    aba.title = "Vendas BR"
    aba.append([])
    aba.append(["Neste relatório, você encontra as informações das suas vendas. (PLANILHA DE TESTE, DADOS INVENTADOS)"])
    aba.append(["Ir para Faturas e relatórios das suas tarifas"])
    if aviso:
        aba.append([AVISO_ML])
    aba.append([f"Vendas  Status das suas vendas em {momento.day} de {MESES[momento.month - 1]} "
                f"de {momento.year}, às {momento:%H:%M} hs."])
    aba.append(["Vendas", "Publicidade", "Anúncios", "Faturamento ao comprador", "Compradores",
                "Envios", "Devoluções", "Reclamações"])
    aba.append(cabecalho)
    for valores in linhas:
        aba.append(valores)
    caminho = PASTA / nome
    livro.save(caminho)
    print(f"Gerada: {caminho}")


def gerar():
    PASTA.mkdir(parents=True, exist_ok=True)
    momento = agora().replace(second=0, microsecond=0)  # data do relatório = agora
    hoje = momento.date()
    coleta1 = proximo_dia_coleta(hoje)        # a coleta que a importação reserva
    coleta3 = proximo_dia_coleta(proximo_dia_coleta(coleta1))  # dias depois: só previsão
    ontem = datetime.combine(hoje - timedelta(days=1), time())

    def vendida(horas):
        """Data da venda: ontem, na hora informada (horas maiores = mais recente)."""
        return ontem + timedelta(hours=horas)

    base = 2000099100000000  # números de venda inventados (16 dígitos, como os do ML)

    # ----- Planilha 1: primeira importação -----
    salvar("vendas-teste-1.xlsx", momento, [
        linha(base + 1, vendida(9), coleta_do_dia(coleta1), PREPARAR, "FT4042",
              titulo="Bucha da bandeja dianteira"),
        # SKU com o código do FABRICANTE, escrito com espaço e hífen (RN02 e RN07)
        linha(base + 2, vendida(10), coleta_do_dia(coleta1), PREPARAR, "BK - 1020",
              titulo="Bucha da bandeja dianteira"),
        # 2 unidades, mas só 1 peça no estoque: vai inteira por drop (RN10)
        linha(base + 3, vendida(11), coleta_do_dia(coleta1), PREPARAR, "FT5100", unidades=2,
              titulo="Coxim do motor"),
        # SKU que não existe no Hibrix: drop "SKU sem cadastro" (RN07)
        linha(base + 4, vendida(12), coleta_do_dia(coleta1), PREPARAR, "ZZ9999",
              titulo="Peça sem cadastro"),
        # Perdeu a coleta: atrasada, data limite = dia do relatório
        linha(base + 5, vendida(8), PRONTO, ATRASADA, "FT4042",
              titulo="Bucha da bandeja dianteira"),
        # Coleta daqui a alguns dias: não reserva agora, aparece na previsão (RN34)
        linha(base + 6, vendida(13), coleta_do_dia(coleta3), PREPARAR, "FT5100",
              titulo="Coxim do motor"),
        # Pacote com diversos produtos (o número é o do pacote)
        linha(base + 7, vendida(14), coleta_do_dia(coleta1), PREPARAR, "FT6200", pacote="Sim",
              titulo="Batente do amortecedor"),
        # Full: o ML despacha do centro dele → ignorada
        linha(base + 8, vendida(15), FULL, "Chega entre os dias 2 e 4 dez", "FT4042",
              entrega=ENVIO_FULL, titulo="Bucha da bandeja dianteira"),
        # Cancelada antes de entrar no Hibrix → ignorada
        linha(base + 9, vendida(16), CANCELADA, " ", "FT5100", titulo="Coxim do motor"),
        # Linha sem SKU → ignorada, com o motivo no relatório (RN21)
        linha(base + 10, vendida(17), coleta_do_dia(coleta1), PREPARAR, "", titulo="Anúncio sem SKU"),
    ])

    # ----- Planilha 2: o relatório de mais tarde, no mesmo dia -----
    mais_tarde = momento + timedelta(minutes=30)
    salvar("vendas-teste-2.xlsx", mais_tarde, [
        # A venda 1 foi cancelada no ML: cancela no Hibrix e libera a peça (RN14)
        linha(base + 1, vendida(9), CANCELADA, " ", "FT4042", titulo="Bucha da bandeja dianteira"),
        # A venda 2 continua igual: já cadastrada, não duplica (RN06)
        linha(base + 2, vendida(10), coleta_do_dia(coleta1), PREPARAR, "BK - 1020",
              titulo="Bucha da bandeja dianteira"),
        # Venda nova
        linha(base + 11, mais_tarde - timedelta(minutes=10), coleta_do_dia(coleta1), PREPARAR, "FT5100",
              titulo="Coxim do motor"),
    ])

    # ----- Planilha inválida: a coluna W não se chama "SKU" -----
    errado = list(CABECALHO)
    errado[W] = "Código"
    salvar("vendas-teste-invalida.xlsx", momento, [
        linha(base + 12, vendida(9), coleta_do_dia(coleta1), PREPARAR, "FT4042"),
    ], cabecalho=errado)

    # ----- Planilha com a linha de aviso do ML e as situações sem data -----
    # A data do relatório desce para a linha 5 e o cabeçalho para a linha 7
    salvar("vendas-teste-aviso.xlsx", momento, [
        # Só falta a nota fiscal: vai na próxima coleta (RN12)
        linha(base + 20, vendida(9), NFE, "", "FT4042", titulo="Bucha da bandeja dianteira"),
        # As quatro abaixo saem hoje (data limite = data do relatório)
        linha(base + 21, vendida(10), PRONTO, "", "FT5100", titulo="Coxim do motor"),
        linha(base + 22, vendida(11), ETIQUETA_IMPRESSA, "", "FT6200", titulo="Batente do amortecedor"),
        linha(base + 23, vendida(12), ETIQUETA_PRONTA, "", "FT4042", titulo="Bucha da bandeja dianteira"),
        linha(base + 24, vendida(13), REAGENDADO, "", "ZZ9999", titulo="Peça sem cadastro"),
    ], aviso=True)

    print(f"Data do relatório: {momento:%d/%m/%Y %H:%M}. Próxima coleta: {coleta1:%d/%m/%Y}. "
          f"Venda da previsão: coleta de {coleta3:%d/%m/%Y}.")


if __name__ == "__main__":
    gerar()
