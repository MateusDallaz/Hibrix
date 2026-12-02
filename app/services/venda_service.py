"""
Regras das vendas do ML (RF08, RF10, RF11, RN06, RN11, RN13 a RN15).

- RN06: o número do pedido é único e também não pode repetir um número de
  pacote (pack_id) já gravado, nem o contrário. Assim, a mesma venda vinda
  pela API e pela planilha nunca é cadastrada duas vezes.
- RN13: o status anda uma etapa por vez, conforme a origem do envio:
      Interno: Pendente → Separada → Enviada
      Drop:    Pendente → Pedida ao fornecedor → Enviada
  Venda "a definir" ainda não tem sequência; primeiro precisa da reserva.
- RN14: cancelar só antes de Enviada; libera as peças reservadas.
- RN15: depois de Enviada a origem não muda (nenhuma função muda a origem
  de uma venda que não está "a definir").
"""
from datetime import datetime, time, timedelta

from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, selectinload

from app.database import transacao
from app.datas import agora, hoje
from app.models import Alocacao, ContaML, Importacao, Log, Venda
from app.rotulos import rotulo
from app.services import cruzamento_service
from app.services.coleta_service import proximo_dia_coleta
from app.services.erros import ErroNegocio, RegistroNaoEncontrado
from app.services.log_service import registrar_log
from app.validations.vendas import validar_venda_manual

MSG_CORRIJA = "Confira os campos destacados."

# RN13: próximo status permitido, conforme a origem e o status atual
PROXIMO_STATUS = {
    "interno": {"pendente": "separada", "separada": "enviada"},
    "drop": {"pendente": "pedida_fornecedor", "pedida_fornecedor": "enviada"},
}
STATUS_FINAIS = ("enviada", "cancelada", "concluida")  # RN14: daqui não se cancela


def proximo_status(venda):
    """O próximo status da sequência, ou None (a definir, já enviada, cancelada...)."""
    return PROXIMO_STATUS.get(venda.origem_envio, {}).get(venda.status)


def pode_cancelar(venda):
    return venda.canal == "ml" and venda.status not in STATUS_FINAIS


def carregar_vendas(consulta):
    """Traz junto o produto, a conta e as peças, para a página não fazer consultas extras."""
    return consulta.options(
        joinedload(Venda.produto), joinedload(Venda.conta_ml),
        selectinload(Venda.alocacoes).joinedload(Alocacao.peca),
    )


# ===========================================================================
# CONSULTAS
# ===========================================================================
def listar_vendas(status="", origem="", data_de=None, data_ate=None):
    """Lista da T03 com filtros. Datas filtram pela data da venda."""
    with transacao() as sessao:
        consulta = carregar_vendas(sessao.query(Venda).filter(Venda.canal == "ml"))
        if status:
            consulta = consulta.filter(Venda.status == status)
        if origem:
            consulta = consulta.filter(Venda.origem_envio == origem)
        if data_de:
            consulta = consulta.filter(Venda.data_venda >= data_de)
        if data_ate:
            # até o fim do dia: menor que o dia seguinte às 00:00
            consulta = consulta.filter(
                Venda.data_venda < datetime.combine(data_ate + timedelta(days=1), time()))
        return consulta.order_by(Venda.data_venda.desc()).limit(500).all()


def listar_contas_ativas():
    with transacao() as sessao:
        return sessao.query(ContaML).filter(ContaML.ativa.is_(True)).order_by(ContaML.apelido).all()


def contar_volumes(vendas_internas):
    """Volumes: vendas do mesmo pacote (pack_id) vão na mesma caixa."""
    return len({venda.pack_id or venda.pedido_ml for venda in vendas_internas})


def lista_de_envios(dia_coleta, com_previsao, dia_de_hoje=None):
    """
    Dados da T02 (RF10, RN12):
    - envios: vendas não enviadas com data limite até o dia de coleta,
      incluindo as atrasadas, separadas por DIA e, dentro do dia, por origem:
        "hoje"   → data limite até hoje (inclui as atrasadas);
        "amanha" → data limite depois de hoje e até o dia de coleta (o dia
                   escolhido na tela, que pode não ser amanhã em feriado).
      Cada venda aparece num dia só. A separação é só para exibir: a reserva
      (reservar_para_coleta) continua valendo para tudo até o dia de coleta.
    - previsao: vendas dos dias seguintes com a previsão interno/drop (RN34).
    dia_de_hoje: só para os testes; o padrão é hoje() (horário de Brasília).
    """
    dia_de_hoje = dia_de_hoje or hoje()
    with transacao() as sessao:
        da_coleta = carregar_vendas(sessao.query(Venda)).filter(
            Venda.canal == "ml",
            Venda.status.notin_(STATUS_FINAIS),
            Venda.data_limite_envio <= dia_coleta,
        ).order_by(*cruzamento_service.ORDEM_DE_PRIORIDADE).all()

        previsao = []
        if com_previsao:
            futuras = carregar_vendas(sessao.query(Venda)).filter(
                Venda.canal == "ml", Venda.status == "pendente",
                Venda.origem_envio == "a_definir", Venda.data_limite_envio > dia_coleta,
            ).order_by(*cruzamento_service.ORDEM_DE_PRIORIDADE).all()
            previsao = cruzamento_service.prever_vendas(sessao, futuras)

        # Regra nova da RN35: vendas drop sem cadastro, ainda Pendentes, cujo SKU
        # agora bate com um produto. A tela avisa para fazer a reserva de novo.
        drops_com_cadastro_novo = sum(
            1 for venda in da_coleta
            if venda.origem_envio == "drop" and venda.status == "pendente"
            and venda.produto_id is None
            and cruzamento_service.encontrar_produto(sessao, venda.sku_venda) is not None
        )

    # dia → origem → vendas (a ordem de prioridade da consulta é mantida)
    dias = {dia: {"interno": [], "drop": [], "a_definir": []} for dia in ("hoje", "amanha")}
    for venda in da_coleta:
        dia = "hoje" if venda.data_limite_envio <= dia_de_hoje else "amanha"
        dias[dia][venda.origem_envio].append(venda)

    for blocos in dias.values():
        blocos["total"] = len(blocos["interno"]) + len(blocos["drop"]) + len(blocos["a_definir"])
        blocos["volumes"] = contar_volumes(blocos["interno"])

    internas = dias["hoje"]["interno"] + dias["amanha"]["interno"]
    return {
        "dias": dias,
        # Topo da tela: tudo o que ainda não saiu vai na próxima coleta (hoje + amanhã)
        "volumes_internos": contar_volumes(internas),
        "total_interno": len(internas),
        "total_drop": len(dias["hoje"]["drop"]) + len(dias["amanha"]["drop"]),
        "total_a_definir": len(dias["hoje"]["a_definir"]) + len(dias["amanha"]["a_definir"]),
        "previsao": previsao,
        "drops_com_cadastro_novo": drops_com_cadastro_novo,
    }


# ===========================================================================
# VENDA MANUAL (RF08)
# ===========================================================================
def numero_ja_usado(sessao, numero):
    """RN06: o número já aparece como pedido ou como pacote de alguma venda?"""
    return sessao.query(Venda.id).filter(
        or_(Venda.pedido_ml == numero, Venda.pack_id == numero)).first() is not None


def registrar_venda_manual(formulario, ator, ip):
    """
    Grava a venda, já cruza com o estoque e devolve (venda, resumo da reserva).
    Tudo numa transação só: se a reserva falhar, a venda também não fica (RN22).
    """
    dados, erros = validar_venda_manual(formulario)

    with transacao() as sessao:
        if dados["pedido_ml"] and numero_ja_usado(sessao, dados["pedido_ml"]):
            erros["pedido_ml"] = "Este pedido já está cadastrado (RN06)."
        # Pacote igual ao de outra venda é normal (várias vendas no mesmo pacote).
        # Só é erro se o número do pacote for o PEDIDO de outra venda.
        if dados["pack_id"] and sessao.query(Venda.id).filter(
                Venda.pedido_ml == dados["pack_id"]).first():
            erros["pack_id"] = "Este número já é um pedido cadastrado (RN06)."
        if dados["conta_ml_id"]:
            conta = sessao.get(ContaML, dados["conta_ml_id"])
            if conta is None or not conta.ativa:
                erros["conta_ml_id"] = "Conta não encontrada ou inativa."
        if erros:
            raise ErroNegocio(MSG_CORRIJA, erros)

        # Cada venda manual fica registrada no histórico de importações (RF15)
        importacao = Importacao(origem="manual", qtd_importadas=1, qtd_ignoradas=0,
                                conta_ml_id=dados["conta_ml_id"], usuario_id=ator.id,
                                data_hora=agora())  # horário de Brasília (app/datas.py)
        sessao.add(importacao)
        sessao.flush()

        produto = cruzamento_service.encontrar_produto(sessao, dados["sku_venda"])  # RN07
        venda = Venda(canal="ml", status="pendente", origem_envio="a_definir",
                      produto_id=produto.id if produto else None,
                      importacao_id=importacao.id, usuario_id=ator.id, **dados)
        sessao.add(venda)
        sessao.flush()  # a venda precisa estar no banco para o cruzamento enxergá-la

        resumo = cruzamento_service.reservar_vendas(sessao, proximo_dia_coleta())
        registrar_log(sessao, "auditoria", "venda_cadastrada", usuario_id=ator.id,
                      entidade="vendas", entidade_id=venda.id,
                      detalhes=f"pedido {venda.pedido_ml}, SKU {venda.sku_venda}, "
                               f"qtd {venda.quantidade}, origem {venda.origem_envio}"
                               + ("" if produto else " (SKU sem cadastro)"),
                      ip=ip)
        return venda, resumo


def reservar_para_coleta(dia_coleta, ator, ip):
    """Botão "Reservar para esta coleta" da T02 (J1 passo 3)."""
    with transacao() as sessao:
        resumo = cruzamento_service.reservar_vendas(sessao, dia_coleta)
        if any(resumo.values()):
            registrar_log(sessao, "auditoria", "reservas_processadas", usuario_id=ator.id,
                          detalhes=f"coleta {dia_coleta:%d/%m/%Y}: {resumo['interno']} interno, "
                                   f"{resumo['drop']} drop ({resumo['sem_cadastro']} sem cadastro)",
                          ip=ip)
        return resumo


# ===========================================================================
# STATUS (RF11, RN13 a RN15)
# ===========================================================================
def buscar_venda(sessao, venda_id):
    venda = carregar_vendas(sessao.query(Venda)).filter(Venda.id == venda_id).first()
    if venda is None or venda.canal != "ml":
        raise RegistroNaoEncontrado("Venda não encontrada.")
    return venda


def motivo_sem_proximo(venda):
    """Por que esta venda não tem próximo status (texto curto para as mensagens)."""
    if venda.status in ("enviada", "concluida"):
        return f"já está {rotulo(venda.status)}"
    if venda.status == "cancelada":
        return "está cancelada"
    if venda.origem_envio == "a_definir":
        return "ainda está a definir: faça a reserva antes"
    return f"não tem próxima etapa a partir de \"{rotulo(venda.status)}\""


def avancar_status(venda_id, novo_status, ator, ip, status_visto=None):
    """
    Avança a venda para o próximo status (RF11, RN13: sem pular etapas).
    - novo_status=None: usa o próximo da sequência (usado pela edição em massa).
    - status_visto: o status que a tela mostrava. Se a venda mudou desde então
      (outra pessoa avançou ou cancelou), recusa: assim uma venda nunca avança
      duas etapas por causa de uma tela desatualizada.
    A venda e o seu log vão na mesma transação (RN22, RN53).
    """
    with transacao() as sessao:
        venda = buscar_venda(sessao, venda_id)
        if status_visto is not None and venda.status != status_visto:
            raise ErroNegocio(f"Pedido {venda.pedido_ml}: o status mudou para "
                              f"\"{rotulo(venda.status)}\" enquanto a tela estava aberta.")
        esperado = proximo_status(venda)
        if novo_status is None:
            if esperado is None:
                raise ErroNegocio(f"Pedido {venda.pedido_ml}: {motivo_sem_proximo(venda)}.")
            novo_status = esperado
        if esperado is None or novo_status != esperado:
            raise ErroNegocio(
                f"Pedido {venda.pedido_ml}: não é possível passar de "
                f"\"{venda.status}\" para \"{novo_status}\". O status segue a sequência "
                "sem pular etapas (RN13).")

        anterior = venda.status
        venda.status = novo_status
        if novo_status == "enviada":
            for alocacao in venda.alocacoes:  # as peças saem do estoque
                alocacao.peca.status = "enviada"

        registrar_log(sessao, "auditoria", "venda_status", usuario_id=ator.id,
                      entidade="vendas", entidade_id=venda.id,
                      detalhes=f"pedido {venda.pedido_ml}: {anterior} → {novo_status}", ip=ip)
        return venda


def avancar_em_massa(itens, ator, ip):
    """
    Edição em massa da T02: avança cada venda para o PRÓXIMO status dela,
    reaproveitando avancar_status (a mesma regra do botão de cada linha).
    itens: lista de (venda_id, status_visto), já validada
    (validations.vendas.validar_selecao_em_massa).

    Cada venda vai na SUA transação, com o seu log (RN22, RN53): uma venda
    que não pode avançar não desfaz as outras (resultado parcial).
    Devolve (avancadas, falhas): avancadas = [pedido_ml],
    falhas = [texto com o pedido e o motivo].
    """
    avancadas, falhas = [], []
    for venda_id, status_visto in itens:
        try:
            venda = avancar_status(venda_id, None, ator, ip, status_visto)
            avancadas.append(venda.pedido_ml)
        except RegistroNaoEncontrado:
            falhas.append(f"venda {venda_id} não encontrada")
        except ErroNegocio as erro:
            # A mensagem já vem como "Pedido 2000...: motivo."; tira o ponto final
            falhas.append(erro.mensagem.rstrip("."))
    return avancadas, falhas


# ===========================================================================
# CANCELADAS: BAIXA NO SISTEMA DA LOJA (2ERP) — seção da T02
# ===========================================================================
# Quando um pedido do ML é cancelado, a loja precisa dar baixa no 2ERP. O
# Hibrix só controla QUAIS já tiveram baixa: não muda status nem peças.
DIAS_PARA_BAIXA = 15  # canceladas mais antigas não aparecem (não lotam a lista)


def canceladas_aguardando_baixa():
    """
    Vendas do ML canceladas nos últimos DIAS_PARA_BAIXA dias e ainda sem baixa.
    Devolve [(venda, cancelada_em)], da mais recente para a mais antiga.

    A data do cancelamento vem do log "venda_cancelada" (todo cancelamento,
    pelo botão ou pela planilha, passa por cancelar_na_sessao e grava esse log).
    É melhor que o atualizado_em da venda: o log é gravado com a hora de
    Brasília pelo Python, e o atualizado_em usa o relógio do MySQL (UTC na
    AlwaysData) e muda em qualquer alteração. Uma consulta só:

        SELECT vendas.*, c.cancelada_em FROM vendas
        JOIN (SELECT entidade_id, MAX(data_hora) AS cancelada_em FROM logs
              WHERE acao = 'venda_cancelada' AND entidade = 'vendas'
              GROUP BY entidade_id) c ON c.entidade_id = vendas.id
        WHERE canal = 'ml' AND status = 'cancelada' AND baixa_loja_em IS NULL
          AND c.cancelada_em >= agora - 15 dias
        ORDER BY c.cancelada_em DESC
    """
    with transacao() as sessao:
        cancelamentos = (
            sessao.query(Log.entidade_id.label("venda_id"), func.max(Log.data_hora).label("cancelada_em"))
            .filter(Log.acao == "venda_cancelada", Log.entidade == "vendas")
            .group_by(Log.entidade_id)
            .subquery()
        )
        return (
            carregar_vendas(sessao.query(Venda, cancelamentos.c.cancelada_em))
            .join(cancelamentos, cancelamentos.c.venda_id == Venda.id)
            .filter(Venda.canal == "ml", Venda.status == "cancelada", Venda.baixa_loja_em.is_(None),
                    cancelamentos.c.cancelada_em >= agora() - timedelta(days=DIAS_PARA_BAIXA))
            .order_by(cancelamentos.c.cancelada_em.desc())
            .all()
        )


def registrar_baixa_loja(venda_id, ator, ip):
    """
    Botão "Baixa feita": marca que a venda cancelada já teve baixa no 2ERP.
    Devolve (venda, gravou). gravou = False quando a baixa já existia: não é
    erro (outra pessoa pode ter clicado antes), a rota só avisa.
    A marcação e o log vão na mesma transação (RN22, RN53).
    """
    with transacao() as sessao:
        venda = buscar_venda(sessao, venda_id)  # só canal ML; senão "não encontrada"
        if venda.status != "cancelada":
            raise ErroNegocio(f"Pedido {venda.pedido_ml}: só venda cancelada recebe baixa "
                              f"(está {rotulo(venda.status)}).")
        if venda.baixa_loja_em is not None:
            return venda, False

        venda.baixa_loja_em = agora()  # horário de Brasília (app/datas.py)
        registrar_log(sessao, "auditoria", "venda_baixa_loja", usuario_id=ator.id,
                      entidade="vendas", entidade_id=venda.id,
                      detalhes=f"pedido {venda.pedido_ml}: baixa no sistema da loja em "
                               f"{venda.baixa_loja_em:%d/%m/%Y %H:%M} por {ator.nome}",
                      ip=ip)
        return venda, True


def cancelar_venda(venda_id, ator, ip):
    """RN14: só antes de Enviada. As peças reservadas voltam a Disponível."""
    with transacao() as sessao:
        venda = buscar_venda(sessao, venda_id)
        if not pode_cancelar(venda):
            raise ErroNegocio(f"Pedido {venda.pedido_ml}: venda {venda.status} não pode ser cancelada (RN14).")
        cancelar_na_sessao(sessao, venda, ator, ip)
        return venda


def cancelar_na_sessao(sessao, venda, ator, ip, motivo=""):
    """
    O cancelamento em si, usando a sessão de quem chamou. Usado pelo botão
    Cancelar e pela importação da planilha (venda cancelada no ML), para as
    duas seguirem a mesma regra. Quem chama confere pode_cancelar() antes.
    """
    liberadas = []
    for alocacao in list(venda.alocacoes):
        alocacao.peca.status = "disponivel"
        liberadas.append(str(alocacao.peca_id))
        sessao.delete(alocacao)  # a peça não atende mais esta venda

    anterior = venda.status
    venda.status = "cancelada"
    registrar_log(sessao, "auditoria", "venda_cancelada", usuario_id=ator.id,
                  entidade="vendas", entidade_id=venda.id,
                  detalhes=f"pedido {venda.pedido_ml}: {anterior} → cancelada"
                           + (f"; peças liberadas: {', '.join(liberadas)}" if liberadas else "")
                           + (f" ({motivo})" if motivo else ""),
                  ip=ip)
