"""
Venda de balcão da Super Parts (RF16, RN25 a RN28, RN37, RN38).

- RN25: só peça Disponível pode ser vendida no balcão. Peça Reservada para o
  ML (ou avariada, bloqueada...) é recusada como "indisponível", sem dizer o
  motivo, porque o Vendedor não pode ver o motivo (RN38).
- RN26: a venda grava quem registrou e já nasce Concluída. A peça passa a
  "Vendida no balcão" e sai do estoque e do valor (RN20 só soma Disponível
  e Reservada).
- RN28: só quem tem "cancelar venda de balcão" cancela (conferido na rota).
  O cancelamento devolve a peça para Disponível.
- RN37: se a peça estava prevista para uma venda futura do ML, essa previsão
  vira drop. O sistema compara a previsão antes e depois da venda e devolve
  os pedidos afetados, para avisar quem tem "ver previsões".

A venda de balcão usa as mesmas tabelas da venda do ML: uma linha em
"vendas" (canal balcão, sem pedido) e uma em "alocacoes" ligando a peça.
"""
from sqlalchemy.orm import joinedload

from app.database import transacao
from app.datas import agora
from app.models import Alocacao, Peca, Usuario, Venda
from app.services import cruzamento_service
from app.services.erros import ErroNegocio, RegistroNaoEncontrado
from app.services.log_service import registrar_log


def previstas_como_interno(sessao, produto_id):
    """
    Pedidos do ML ainda "a definir" que, com o estoque de agora, sairiam
    deste produto pelo estoque interno (a mesma simulação da T02, RN34).
    """
    vendas = cruzamento_service.vendas_aguardando_definicao(sessao)  # já na ordem da RN09
    previsoes = cruzamento_service.prever_vendas(sessao, vendas)
    return {venda.pedido_ml for venda, origem, _ in previsoes
            if origem == "interno" and venda.produto_id == produto_id}


def vender_no_balcao(peca_id, ator, ip):
    """Registra a venda. Devolve (venda, peca, pedidos_que_viraram_drop)."""
    with transacao() as sessao:
        peca = (
            sessao.query(Peca)
            .options(joinedload(Peca.produto))
            .filter(Peca.id == peca_id)
            # Trava a peça até o fim da transação: se a reserva do ML ou outro
            # vendedor tentar usar a mesma peça ao mesmo tempo, espera a vez
            .with_for_update()
            .first()
        )
        if peca is None:
            raise RegistroNaoEncontrado("Peça não encontrada.")
        if peca.status != "disponivel":  # RN25 (mensagem sem o motivo, RN38)
            raise ErroNegocio(f"A peça {peca.id} está indisponível e não pode ser vendida no balcão.")

        antes = previstas_como_interno(sessao, peca.produto_id)  # RN37

        venda = Venda(canal="balcao", status="concluida", origem_envio="interno",
                      sku_venda=peca.produto.codigo_interno, quantidade=1,
                      data_venda=agora(), produto_id=peca.produto_id, usuario_id=ator.id)
        sessao.add(venda)
        sessao.flush()  # a venda precisa do id para a alocação
        sessao.add(Alocacao(venda_id=venda.id, peca_id=peca.id, data_reserva=agora()))
        peca.status = "vendida_balcao"
        sessao.flush()  # a nova previsão precisa enxergar a peça já vendida

        viraram_drop = sorted(antes - previstas_como_interno(sessao, peca.produto_id))

        registrar_log(sessao, "auditoria", "venda_balcao", usuario_id=ator.id,
                      entidade="vendas", entidade_id=venda.id,
                      detalhes=f"peça {peca.id} ({peca.produto.codigo_interno})"
                               + (f"; previsão passou para drop: pedidos "
                                  f"{', '.join(map(str, viraram_drop))} (RN37)" if viraram_drop else ""),
                      nivel="aviso" if viraram_drop else "info", ip=ip)
        return venda, peca, viraram_drop


def cancelar_venda_balcao(venda_id, ator, ip):
    """RN28: desfaz a venda registrada por engano; a peça volta a Disponível."""
    with transacao() as sessao:
        venda = (
            sessao.query(Venda)
            .options(joinedload(Venda.alocacoes).joinedload(Alocacao.peca))
            .filter(Venda.id == venda_id, Venda.canal == "balcao")
            .first()
        )
        if venda is None:
            raise RegistroNaoEncontrado("Venda de balcão não encontrada.")
        if venda.status != "concluida":
            raise ErroNegocio("Esta venda de balcão já foi cancelada.")

        pecas = []
        for alocacao in list(venda.alocacoes):
            if alocacao.peca.status != "vendida_balcao":
                # Não deveria acontecer: a peça só sai deste status pelo cancelamento
                raise ErroNegocio(f"A peça {alocacao.peca_id} não está mais como vendida no balcão; "
                                  "confira o histórico antes de cancelar.")
            alocacao.peca.status = "disponivel"
            pecas.append(str(alocacao.peca_id))
            sessao.delete(alocacao)  # mesmo padrão do cancelamento do ML (RN14)

        venda.status = "cancelada"
        registrar_log(sessao, "auditoria", "venda_balcao_cancelada", usuario_id=ator.id,
                      entidade="vendas", entidade_id=venda.id,
                      detalhes=f"peça(s) {', '.join(pecas)} de volta para Disponível", ip=ip)
        return venda, pecas


def vendas_recentes(limite=20):
    """
    Últimas vendas de balcão para a T04, com o produto, a peça (se ainda
    estiver ligada) e quem registrou.
    """
    with transacao() as sessao:
        return (
            sessao.query(Venda, Usuario.nome)
            .outerjoin(Usuario, Venda.usuario_id == Usuario.id)
            .options(joinedload(Venda.produto), joinedload(Venda.alocacoes))
            .filter(Venda.canal == "balcao")
            .order_by(Venda.data_venda.desc(), Venda.id.desc())
            .limit(limite)
            .all()
        )
