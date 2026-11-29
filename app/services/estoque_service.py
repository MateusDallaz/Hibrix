"""
Estoque interno: valor (RF14), lista de peças (T04), histórico (RF13, T05),
mudança de condição (RF12) e entrada manual de peças (RF04, na T06).

- RN20: o valor soma o custo das unidades Disponíveis e Reservadas, por
  fornecedor e no total. Avariadas e Bloqueadas aparecem à parte, fora do
  total. Enviadas e vendidas no balcão não contam (já saíram da loja).
- RN19: Disponível → Avariada a qualquer momento, com descrição.
        Avariada → Disponível só com justificativa (caso raro).
- RN18: Bloqueada só sai com confirmação manual da condição (liberar).
"""
from decimal import Decimal

from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload

from app.database import transacao
from app.datas import agora
from app.models import Alocacao, Devolucao, Fornecedor, Peca, Produto, Venda
from app.services.erros import ErroNegocio, RegistroNaoEncontrado
from app.services.log_service import registrar_log
from app.validations.cadastros import normalizar_codigo
from app.validations.estoque import TAMANHO_MAX_DESCRICAO, validar_entrada, validar_texto

EM_ESTOQUE = ("disponivel", "reservada", "avariada", "bloqueada")  # peça fisicamente na loja
CONTAM_NO_VALOR = ("disponivel", "reservada")  # RN20
A_PARTE = ("avariada", "bloqueada")            # RN20

# RF12/RN18/RN19: (status atual, novo status) → o que o texto obrigatório significa
MUDANCAS_DE_CONDICAO = {
    ("disponivel", "avariada"): "descrição da avaria",
    ("avariada", "disponivel"): "justificativa",
    ("bloqueada", "disponivel"): "confirmação da condição",
    ("bloqueada", "avariada"): "descrição da avaria",
}


def mudancas_possiveis(status):
    """Para a T05 mostrar só os botões permitidos: [(novo_status, texto pedido)]."""
    return [(novo, texto) for (atual, novo), texto in MUDANCAS_DE_CONDICAO.items() if atual == status]


# ===========================================================================
# VALOR DO ESTOQUE (RF14, RN20)
# ===========================================================================
def resumo_do_valor():
    """
    Devolve {"fornecedores": [...], "total": Decimal, "unidades": n,
             "avarias_total": Decimal, "avarias_unidades": n}.
    Uma consulta só, agrupando por fornecedor e status.
    """
    with transacao() as sessao:
        linhas = (
            sessao.query(Fornecedor.nome, Peca.status, func.count(Peca.id), func.sum(Peca.custo))
            .join(Produto, Peca.produto_id == Produto.id)
            .join(Fornecedor, Produto.fornecedor_id == Fornecedor.id)
            .filter(Peca.status.in_(EM_ESTOQUE))
            .group_by(Fornecedor.nome, Peca.status)
            .all()
        )

    por_fornecedor = {}
    for nome, status, quantidade, soma in linhas:
        item = por_fornecedor.setdefault(nome, {"nome": nome, "valor": Decimal("0"), "unidades": 0,
                                               "avarias_valor": Decimal("0"), "avarias_unidades": 0})
        soma = Decimal(soma or 0)
        if status in CONTAM_NO_VALOR:
            item["valor"] += soma
            item["unidades"] += quantidade
        else:  # avariada ou bloqueada: à parte
            item["avarias_valor"] += soma
            item["avarias_unidades"] += quantidade

    fornecedores = sorted(por_fornecedor.values(), key=lambda f: f["nome"])
    return {
        "fornecedores": fornecedores,
        "total": sum((f["valor"] for f in fornecedores), Decimal("0")),
        "unidades": sum(f["unidades"] for f in fornecedores),
        "avarias_total": sum((f["avarias_valor"] for f in fornecedores), Decimal("0")),
        "avarias_unidades": sum(f["avarias_unidades"] for f in fornecedores),
    }


# ===========================================================================
# LISTA DE PEÇAS (T04)
# ===========================================================================
def listar_pecas(fornecedor_id=None, status="em_estoque", busca=""):
    """status: um status da peça, "em_estoque" (padrão) ou "todos"."""
    with transacao() as sessao:
        consulta = (
            sessao.query(Peca)
            .join(Produto, Peca.produto_id == Produto.id)
            .options(joinedload(Peca.produto).joinedload(Produto.fornecedor))
        )
        if status == "em_estoque":
            consulta = consulta.filter(Peca.status.in_(EM_ESTOQUE))
        elif status != "todos":
            consulta = consulta.filter(Peca.status == status)
        if fornecedor_id:
            consulta = consulta.filter(Produto.fornecedor_id == fornecedor_id)
        busca = (busca or "").strip()
        if busca:
            codigo = normalizar_codigo(busca)
            condicoes = [Produto.nome.ilike(f"%{busca}%")]
            if codigo:
                condicoes += [Produto.codigo_interno.contains(codigo),
                              Produto.codigo_fabricante.contains(codigo)]
            consulta = consulta.filter(or_(*condicoes))
        return consulta.order_by(Produto.codigo_interno, Peca.id).limit(500).all()


def quantidade_bloqueadas():
    """Para o alerta da T04 (RN18)."""
    with transacao() as sessao:
        return sessao.query(func.count(Peca.id)).filter(Peca.status == "bloqueada").scalar()


# ===========================================================================
# DETALHE DA PEÇA (T05, RF13)
# ===========================================================================
def detalhe_da_peca(peca_id):
    """
    Devolve (peca, linha_do_tempo). A linha do tempo junta, em ordem de data,
    as vendas que a peça atendeu e as devoluções que ela teve.
    """
    with transacao() as sessao:
        peca = (
            sessao.query(Peca)
            .options(joinedload(Peca.produto).joinedload(Produto.fornecedor))
            .filter(Peca.id == peca_id).first()
        )
        if peca is None:
            raise RegistroNaoEncontrado("Peça não encontrada.")

        eventos = []
        for alocacao, venda in (
            sessao.query(Alocacao, Venda).join(Venda, Alocacao.venda_id == Venda.id)
            .filter(Alocacao.peca_id == peca_id).all()
        ):
            eventos.append({"data": alocacao.data_reserva, "tipo": "venda", "venda": venda})
        for devolucao, pedido in (
            sessao.query(Devolucao, Venda.pedido_ml).join(Venda, Devolucao.venda_id == Venda.id)
            .filter(Devolucao.peca_id == peca_id).all()
        ):
            eventos.append({"data": devolucao.data_entrada, "tipo": "devolucao",
                            "devolucao": devolucao, "pedido": pedido})

    eventos.sort(key=lambda e: e["data"])
    return peca, eventos


# ===========================================================================
# CONDIÇÃO DA PEÇA (RF12, RN18, RN19)
# ===========================================================================
def alterar_condicao(peca_id, novo_status, texto, ator, ip):
    with transacao() as sessao:
        peca = sessao.get(Peca, peca_id)
        if peca is None:
            raise RegistroNaoEncontrado("Peça não encontrada.")

        o_que_pedir = MUDANCAS_DE_CONDICAO.get((peca.status, novo_status))
        if o_que_pedir is None:
            raise ErroNegocio(f"Não é possível mudar a peça {peca.id} de \"{peca.status}\" "
                              f"para \"{novo_status}\".")
        texto, erro = validar_texto(texto, True, f"Informe a {o_que_pedir}.", TAMANHO_MAX_DESCRICAO)
        if erro:
            raise ErroNegocio(erro, {"texto": erro})

        anterior = peca.status
        peca.status = novo_status
        # A descrição da avaria fica só enquanto a peça está avariada;
        # o histórico do texto fica no log.
        peca.descricao_avaria = texto if novo_status == "avariada" else None

        acao = "peca_liberada" if anterior == "bloqueada" else "peca_condicao"
        registrar_log(sessao, "auditoria", acao, nivel="aviso" if anterior == "bloqueada" else "info",
                      usuario_id=ator.id, entidade="pecas", entidade_id=peca.id,
                      detalhes=f"{anterior} → {novo_status}: {texto}", ip=ip)
        return peca


# ===========================================================================
# ENTRADA MANUAL DE PEÇAS (RF04, RN05)
# ===========================================================================
def dar_entrada(formulario, pode_informar_custo, ator, ip):
    """
    Cria as unidades físicas de um produto, todas Disponíveis.
    Devolve (produto, lista de ids das peças criadas).

    RN18: o estoque físico da loja é formado por peças que já voltaram de
    uma venda. Por isso toda peça da entrada manual nasce com 1 retorno: se
    ela for vendida e voltar de novo, chega a 2, fica Bloqueada e gera o
    alerta (devolucao_service.registrar_devolucao).
    """
    dados, erros = validar_entrada(formulario, pode_informar_custo)
    if erros:
        raise ErroNegocio("Confira os campos destacados.", erros)

    with transacao() as sessao:
        produto = sessao.get(Produto, dados["produto_id"])
        if produto is None or not produto.ativo:
            raise ErroNegocio("Confira os campos destacados.",
                              {"produto_id": "Produto não encontrado ou inativo."})

        custo = dados["custo"] or produto.custo_padrao  # RN05: o padrão é a sugestão
        momento = agora()  # todas as peças da entrada com a mesma hora
        pecas = [Peca(produto_id=produto.id, custo=custo, status="disponivel", data_entrada=momento,
                      qtd_retornos=1)  # RN18: já voltou de uma venda (ver acima)
                 for _ in range(dados["quantidade"])]
        sessao.add_all(pecas)
        sessao.flush()  # gera os ids das peças

        ids = [peca.id for peca in pecas]
        registrar_log(sessao, "auditoria", "pecas_entrada", usuario_id=ator.id,
                      entidade="produtos", entidade_id=produto.id,
                      detalhes=f"{len(ids)} peça(s) de {produto.codigo_interno} a R$ {custo}, "
                               f"com 1 retorno (RN18); ids {ids[0]}"
                               + (f" a {ids[-1]}" if len(ids) > 1 else ""),
                      ip=ip)
        return produto, ids
