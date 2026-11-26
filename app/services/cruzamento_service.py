"""
Cruzamento das vendas com o estoque interno (RF09, fluxograma F1).

Duas operações diferentes, que é importante não confundir:

1. RESERVA (reservar_vendas) — grava no banco.
   Só para as vendas com data limite até o dia de coleta (RN35) e para os
   produtos sob encomenda (RN36). A peça reservada sai do "Disponível" e
   não pode mais ser vendida no balcão (RN25). Aqui a venda ganha a origem
   definitiva: "interno" ou "drop".

2. PREVISÃO (prever_vendas) — NÃO grava nada (RN34).
   Para as vendas dos dias seguintes. É só uma simulação com o estoque de
   agora: a peça continua livre para o balcão, porque vender antes é
   dinheiro mais rápido.

As duas seguem as mesmas regras de decisão:
- RN07: o SKU é comparado com o código interno e com o do fabricante.
  Sem produto cadastrado → drop ("SKU sem cadastro").
- RN08: só peça Disponível pode ser usada, e cada peça atende uma venda.
- RN09: as vendas são atendidas pela data limite mais próxima; no empate,
  pela venda mais antiga. Vale entre todas as contas do ML (RN30).
- RN10: venda com quantidade > 1 só é interna se houver peças para TODA a
  quantidade; senão a venda inteira vai por drop (nunca é dividida).
"""
from sqlalchemy import func

from app.models import Alocacao, Peca, Produto, Venda
from app.validations.cadastros import normalizar_codigo

ORDEM_DE_PRIORIDADE = (Venda.data_limite_envio, Venda.data_venda, Venda.id)  # RN09


def encontrar_produto(sessao, sku):
    """
    RN07: procura o produto pelo código interno OU pelo código do fabricante.
    A RN03 garante que um código nunca pertence a dois produtos, então no
    máximo um produto é encontrado.
    """
    codigo = normalizar_codigo(sku)
    if not codigo:
        return None
    return sessao.query(Produto).filter(
        (Produto.codigo_interno == codigo) | (Produto.codigo_fabricante == codigo)
    ).first()


def vendas_aguardando_definicao(sessao):
    """Vendas do ML ainda Pendentes e "a definir", na ordem de prioridade (RN09)."""
    return (
        sessao.query(Venda)
        .filter(Venda.canal == "ml", Venda.status == "pendente",
                Venda.origem_envio == "a_definir")
        .order_by(*ORDEM_DE_PRIORIDADE)
        .all()
    )


def reservar_vendas(sessao, dia_coleta):
    """
    Define a origem e reserva as peças. Recebe a sessão de quem chamou, para
    tudo ir na mesma transação da operação (venda manual, importação...).
    Devolve um resumo: {"interno": n, "drop": n, "sem_cadastro": n}.
    """
    resumo = {"interno": 0, "drop": 0, "sem_cadastro": 0}

    for venda in vendas_aguardando_definicao(sessao):
        # Uma venda sem produto pode ter ganhado cadastro depois que entrou
        if venda.produto_id is None:
            produto = encontrar_produto(sessao, venda.sku_venda)
            venda.produto_id = produto.id if produto else None
        else:
            produto = venda.produto

        na_janela = venda.data_limite_envio <= dia_coleta  # RN35
        sob_encomenda = produto is not None and produto.sob_encomenda  # RN36
        if not na_janela and not sob_encomenda:
            continue  # venda futura: fica só na previsão

        if produto is None:  # RN07
            venda.origem_envio = "drop"
            resumo["drop"] += 1
            resumo["sem_cadastro"] += 1
            continue

        pecas = (
            sessao.query(Peca)
            .filter(Peca.produto_id == produto.id, Peca.status == "disponivel")  # RN08
            .order_by(Peca.data_entrada, Peca.id)  # a peça que está há mais tempo sai primeiro
            .limit(venda.quantidade)
            # Trava essas linhas no MySQL até o fim da transação: se duas pessoas
            # reservarem ao mesmo tempo, a segunda espera e não pega a mesma peça
            .with_for_update()
            .all()
        )

        if len(pecas) == venda.quantidade:  # RN10: só com peças para toda a quantidade
            for peca in pecas:
                peca.status = "reservada"
                sessao.add(Alocacao(venda_id=venda.id, peca_id=peca.id))
            venda.origem_envio = "interno"
            resumo["interno"] += 1
        elif na_janela:
            venda.origem_envio = "drop"
            resumo["drop"] += 1
        # Sob encomenda sem peça e fora da janela: continua "a definir". Se uma
        # peça voltar (devolução) até a véspera, ela ainda pode ser usada.

        # Manda as mudanças para o banco agora. A sessão está com autoflush
        # desligado: sem isso, a próxima venda ainda veria estas peças como
        # Disponíveis e poderia reservar a mesma peça duas vezes (RN08).
        sessao.flush()

    return resumo


def prever_vendas(sessao, vendas):
    """
    RN34: simula o cruzamento das vendas futuras SEM gravar e SEM reservar.
    `vendas` precisa estar na ordem de prioridade (RN09).
    Devolve uma lista de (venda, "interno" ou "drop", motivo).
    """
    # Quantas peças Disponíveis cada produto tem agora (uma consulta só)
    disponiveis = dict(
        sessao.query(Peca.produto_id, func.count(Peca.id))
        .filter(Peca.status == "disponivel")
        .group_by(Peca.produto_id)
        .all()
    )

    previsoes = []
    for venda in vendas:
        produto = venda.produto or encontrar_produto(sessao, venda.sku_venda)
        if produto is None:
            previsoes.append((venda, "drop", "SKU sem cadastro"))
            continue
        livres = disponiveis.get(produto.id, 0)
        if livres >= venda.quantidade:  # RN10
            disponiveis[produto.id] = livres - venda.quantidade  # "gasta" na simulação
            previsoes.append((venda, "interno", ""))
        else:
            previsoes.append((venda, "drop", "sem peças suficientes"))
    return previsoes
