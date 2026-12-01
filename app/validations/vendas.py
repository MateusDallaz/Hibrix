"""
Validações da venda manual (RF08, seção 10 do planejamento).

Mesmo padrão dos outros arquivos de validação: devolve (dados, erros).
O pedido repetido (RN06) é conferido no service, porque depende do banco.
"""
from datetime import date, datetime

from app.models import STATUS_VENDA
from app.validations.cadastros import converter_id, limpar_texto, validar_codigo

MAIOR_BIGINT = 9223372036854775807  # maior número que cabe na coluna BIGINT
QUANTIDADE_MAXIMA = 999


def converter_numero_ml(texto, obrigatorio, nome_do_campo):
    """Número do pedido ou do pacote do ML: só dígitos. Devolve (int ou None, erro)."""
    texto = limpar_texto(texto).replace(" ", "")
    if not texto:
        return None, (f"Informe o {nome_do_campo}." if obrigatorio else None)
    if not (texto.isascii() and texto.isdigit()):  # isascii barra dígitos como "²"
        return None, f"O {nome_do_campo} deve ter só números."
    numero = int(texto)
    if numero == 0 or numero > MAIOR_BIGINT:
        return None, f"{nome_do_campo.capitalize()} inválido."
    return numero, None


def converter_data(texto):
    """'2026-11-27' (campo date do navegador) → date. Devolve None se inválido."""
    try:
        return date.fromisoformat(limpar_texto(texto))
    except ValueError:
        return None


def converter_data_hora(texto):
    """'2026-11-26T14:30' (campo datetime-local) → datetime. None se inválido."""
    try:
        return datetime.fromisoformat(limpar_texto(texto))
    except ValueError:
        return None


def validar_venda_manual(formulario):
    erros = {}

    pedido_ml, erro = converter_numero_ml(formulario.get("pedido_ml"), True, "número do pedido")
    if erro:
        erros["pedido_ml"] = erro
    pack_id, erro = converter_numero_ml(formulario.get("pack_id"), False, "número do pacote")
    if erro:
        erros["pack_id"] = erro

    # RN02: o SKU é normalizado igual aos códigos dos produtos
    sku, erro = validar_codigo(formulario.get("sku_venda"), "SKU")
    if erro:
        erros["sku_venda"] = erro

    texto_qtd = limpar_texto(formulario.get("quantidade"))
    if not (texto_qtd.isascii() and texto_qtd.isdigit()) or int(texto_qtd) < 1:
        erros["quantidade"] = "A quantidade deve ser um número inteiro maior ou igual a 1."
        quantidade = None
    elif int(texto_qtd) > QUANTIDADE_MAXIMA:
        erros["quantidade"] = f"Quantidade acima do limite ({QUANTIDADE_MAXIMA})."
        quantidade = None
    else:
        quantidade = int(texto_qtd)

    data_venda = converter_data_hora(formulario.get("data_venda"))
    if data_venda is None:
        erros["data_venda"] = "Informe uma data e hora válidas."

    data_limite = converter_data(formulario.get("data_limite_envio"))
    if data_limite is None:
        erros["data_limite_envio"] = "Informe uma data válida."
    elif data_venda and data_limite < data_venda.date():
        erros["data_limite_envio"] = "A data limite não pode ser anterior à data da venda (RN11)."

    conta_ml_id = converter_id(formulario.get("conta_ml_id"))
    if conta_ml_id is None:  # RN31: toda venda do ML fica ligada à conta de origem
        erros["conta_ml_id"] = "Escolha a conta do ML."

    dados = {
        "pedido_ml": pedido_ml,
        "pack_id": pack_id,
        "sku_venda": sku,
        "quantidade": quantidade,
        "data_venda": data_venda,
        "data_limite_envio": data_limite,
        "conta_ml_id": conta_ml_id,
    }
    return dados, erros


# ===========================================================================
# EDIÇÃO EM MASSA NA T02 (avançar várias vendas de uma vez)
# ===========================================================================
MAXIMO_EM_MASSA = 200  # limite de vendas por envio do formulário


def validar_selecao_em_massa(valores):
    """
    Cada caixa marcada manda "id:status_visto" (ex.: "123:pendente"): o id da
    venda e o status que a tela mostrava, para o service recusar a venda que
    mudou enquanto a tela estava aberta.
    Devolve (itens, erro): itens = [(id, status_visto)], sem repetidos e na
    ordem da tela; erro = texto quando a seleção inteira é inválida.
    """
    if not valores:
        return [], "Selecione pelo menos uma venda."
    if len(valores) > MAXIMO_EM_MASSA:
        return [], f"Selecione no máximo {MAXIMO_EM_MASSA} vendas de cada vez."

    itens, vistos = [], set()
    for valor in valores:
        id_texto, _, status = limpar_texto(valor).partition(":")
        if not (id_texto.isascii() and id_texto.isdigit()) or int(id_texto) < 1 or status not in STATUS_VENDA:
            return [], "Seleção inválida. Recarregue a página e tente de novo."
        venda_id = int(id_texto)
        if venda_id not in vistos:  # a mesma venda marcada duas vezes conta uma só
            vistos.add(venda_id)
            itens.append((venda_id, status))
    return itens, None
