"""
Validações da T04/T05/T06: devolução (RF05), mudança de condição da peça (RF12)
e entrada manual de peças (RF04).

Mesmo padrão dos outros arquivos: devolve (dados, erros).
As regras que dependem do banco (venda Enviada, peça da venda, 2º retorno)
ficam em services/devolucao_service.py e services/estoque_service.py.
"""
from app.models import CONDICOES_DEVOLUCAO
from app.validations.cadastros import converter_custo, converter_id, limpar_texto

TAMANHO_MAX_DESCRICAO = 1000


def validar_texto(texto, obrigatorio, mensagem_vazio, maximo):
    """Devolve (texto limpo, erro ou None)."""
    texto = limpar_texto(texto)
    if not texto:
        return texto, (mensagem_vazio if obrigatorio else None)
    if len(texto) > maximo:
        return texto, f"Máximo de {maximo} caracteres."
    return texto, None


def validar_devolucao(formulario, pecas_marcadas, origem_envio):
    """
    origem_envio da venda decide o que é pedido (RN17):
    - "interno": quais peças da venda voltaram (caixas marcadas);
    - "drop": quantas unidades voltaram e, opcionalmente, o custo de cada uma.
    """
    erros = {}

    motivo, erro = validar_texto(formulario.get("motivo"), True, "Informe o motivo da devolução.", 200)
    if erro:
        erros["motivo"] = erro

    condicao = limpar_texto(formulario.get("condicao"))
    if condicao not in CONDICOES_DEVOLUCAO:
        erros["condicao"] = "Escolha a condição da peça."

    # RN16: avariada exige descrição da avaria
    descricao, erro = validar_texto(formulario.get("descricao_avaria"), condicao == "avariada",
                                    "Descreva a avaria.", TAMANHO_MAX_DESCRICAO)
    if erro:
        erros["descricao_avaria"] = erro

    dados = {"motivo": motivo, "condicao": condicao,
             "descricao_avaria": descricao if condicao == "avariada" else None}

    if origem_envio == "interno":
        ids = [converter_id(valor) for valor in pecas_marcadas]
        if not ids or None in ids:
            erros["pecas"] = "Marque as peças que voltaram."
        dados["pecas"] = [i for i in ids if i is not None]
    else:
        texto_qtd = limpar_texto(formulario.get("quantidade"))
        if not (texto_qtd.isascii() and texto_qtd.isdigit()) or int(texto_qtd) < 1:
            erros["quantidade"] = "Informe quantas unidades voltaram."
            dados["quantidade"] = None
        else:
            dados["quantidade"] = int(texto_qtd)
        # RN05: custo sugerido é o padrão do produto, mas pode ser alterado
        custo = None
        if limpar_texto(formulario.get("custo")):
            custo, erro = converter_custo(formulario.get("custo"))
            if erro:
                erros["custo"] = erro
        dados["custo"] = custo

    return dados, erros


QUANTIDADE_MAXIMA_ENTRADA = 100  # evita criar milhares de peças por um erro de digitação


def validar_entrada(formulario, pode_informar_custo):
    """
    Entrada manual de peças (carga inicial do estoque e compras, RF04).
    - produto e quantidade (1 a 100) são obrigatórios;
    - custo é opcional: vazio = custo padrão do produto (RN05). Quem não
      tem "ver custos" (RN27) nem vê o campo; o que vier é ignorado.
    Devolve (dados, erros); "custo" fica None quando é para usar o padrão.
    """
    erros = {}

    produto_id = converter_id(formulario.get("produto_id"))
    if produto_id is None:
        erros["produto_id"] = "Escolha o produto."

    texto_qtd = limpar_texto(formulario.get("quantidade"))
    quantidade = None
    if not (texto_qtd.isascii() and texto_qtd.isdigit()) or int(texto_qtd) < 1:
        erros["quantidade"] = "A quantidade deve ser um número inteiro maior ou igual a 1."
    elif int(texto_qtd) > QUANTIDADE_MAXIMA_ENTRADA:
        erros["quantidade"] = f"No máximo {QUANTIDADE_MAXIMA_ENTRADA} peças por entrada."
    else:
        quantidade = int(texto_qtd)

    custo = None
    if pode_informar_custo and limpar_texto(formulario.get("custo")):
        custo, erro = converter_custo(formulario.get("custo"))  # RN05: maior que zero
        if erro:
            erros["custo"] = erro

    return {"produto_id": produto_id, "quantidade": quantidade, "custo": custo}, erros
