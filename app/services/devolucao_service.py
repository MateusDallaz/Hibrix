"""
Registro de devolução (RF05, RN16 a RN18, fluxograma F2).

- RN16: a devolução é sempre de uma venda que existe e está Enviada.
  Motivo e condição são obrigatórios; Avariada exige descrição.
- RN17: a venda de origem decide de onde vem a peça:
    interno → voltam as MESMAS unidades que saíram (o usuário marca quais),
              e cada uma soma 1 retorno;
    drop    → a peça nunca esteve na loja: cria uma unidade nova com 1
              retorno e o custo padrão do produto (pode ser alterado, RN05).
- RN18: unidade com 2 retornos ou mais fica Bloqueada e gera alerta:
  pode ter dano ou incompatibilidade. Só volta com confirmação manual
  (estoque_service.alterar_condicao).
"""
from sqlalchemy import func
from sqlalchemy.orm import joinedload, selectinload

from app.database import transacao
from app.datas import agora
from app.dependencias import tem_permissao
from app.models import Alocacao, Devolucao, Peca, Venda
from app.rotulos import rotulo
from app.services.cruzamento_service import encontrar_produto
from app.services.erros import ErroNegocio
from app.services.log_service import registrar_log
from app.validations.estoque import validar_devolucao
from app.validations.vendas import converter_numero_ml

MSG_CORRIJA = "Confira os campos destacados."
RETORNOS_PARA_BLOQUEAR = 2  # RN18


def carregar_venda(sessao, pedido):
    """
    RN16: busca a venda pelo número do pedido e confere se pode ter devolução.
    Devolve (venda, peças que podem voltar, unidades já devolvidas).
    """
    numero, erro = converter_numero_ml(pedido, True, "número do pedido")
    if erro:
        raise ErroNegocio(erro)

    venda = (
        sessao.query(Venda)
        .options(joinedload(Venda.produto),
                 selectinload(Venda.alocacoes).joinedload(Alocacao.peca))
        .filter(Venda.pedido_ml == numero, Venda.canal == "ml")
        .first()
    )
    if venda is None:
        raise ErroNegocio(f"Pedido {numero} não encontrado.")
    if venda.status != "enviada":
        raise ErroNegocio(
            f"O pedido {numero} está \"{rotulo(venda.status)}\". "
            "Só uma venda Enviada pode ter devolução (RN16).")

    # Só pode voltar a peça que ainda está como Enviada (não voltou antes)
    elegiveis = [a.peca for a in venda.alocacoes if a.peca.status == "enviada"]
    ja_devolvidas = sessao.query(func.count(Devolucao.id)).filter(
        Devolucao.venda_id == venda.id).scalar()
    return venda, elegiveis, ja_devolvidas


def consultar_venda(pedido):
    """Passo 1 da tela: encontrar a venda de origem (J2, passos 1 e 2)."""
    with transacao() as sessao:
        return carregar_venda(sessao, pedido)


def registrar_devolucao(pedido, formulario, pecas_marcadas, ator, ip):
    """
    Passo 2: grava a devolução. Tudo numa transação: as peças, as linhas de
    devolução e o log entram juntos ou nada entra (RN53).
    Devolve {"pecas": [ids], "bloqueadas": [ids]}.
    """
    with transacao() as sessao:
        venda, elegiveis, ja_devolvidas = carregar_venda(sessao, pedido)
        dados, erros = validar_devolucao(formulario, pecas_marcadas, venda.origem_envio)
        if erros:
            raise ErroNegocio(MSG_CORRIJA, erros)

        if venda.origem_envio == "interno":
            # RN17: as mesmas unidades que saíram nesta venda
            por_id = {peca.id: peca for peca in elegiveis}
            invalidas = [str(i) for i in dados["pecas"] if i not in por_id]
            if invalidas:
                raise ErroNegocio(MSG_CORRIJA, {"pecas": "Peça que não saiu nesta venda ou já "
                                                         "foi devolvida: " + ", ".join(invalidas)})
            pecas = [por_id[i] for i in dados["pecas"]]
            for peca in pecas:
                peca.qtd_retornos += 1
        else:
            # RN17: venda drop → unidade nova
            produto = venda.produto or encontrar_produto(sessao, venda.sku_venda)
            if produto is None:
                raise ErroNegocio(f"O SKU {venda.sku_venda} não tem produto cadastrado. "
                                  "Cadastre o produto na T06 antes de registrar a devolução.")
            if ja_devolvidas + dados["quantidade"] > venda.quantidade:
                restante = venda.quantidade - ja_devolvidas
                raise ErroNegocio(MSG_CORRIJA, {"quantidade": f"Esta venda tem {venda.quantidade} "
                                                f"unidade(s); ainda podem voltar {restante}."})
            # RN27: sem "ver custos" o custo digitado é ignorado e vale o padrão
            custo = dados["custo"] if dados["custo"] and tem_permissao(ator, "ver_custos") \
                else produto.custo_padrao
            pecas = []
            for _ in range(dados["quantidade"]):
                peca = Peca(produto_id=produto.id, custo=custo, qtd_retornos=1, data_entrada=agora())
                sessao.add(peca)
                pecas.append(peca)
            sessao.flush()  # as peças novas ganham id

        bloqueadas = []
        for peca in pecas:
            if peca.qtd_retornos >= RETORNOS_PARA_BLOQUEAR:  # RN18
                peca.status = "bloqueada"
                bloqueadas.append(peca.id)
            elif dados["condicao"] == "avariada":
                peca.status = "avariada"
            else:
                peca.status = "disponivel"  # apta: volta para o estoque e para o valor (RN20)
            peca.descricao_avaria = dados["descricao_avaria"]
            sessao.add(Devolucao(venda_id=venda.id, peca_id=peca.id, usuario_id=ator.id,
                                 motivo=dados["motivo"], condicao=dados["condicao"],
                                 descricao_avaria=dados["descricao_avaria"], data_entrada=agora()))

        ids = [peca.id for peca in pecas]
        registrar_log(sessao, "auditoria", "devolucao_registrada", usuario_id=ator.id,
                      entidade="vendas", entidade_id=venda.id,
                      detalhes=f"pedido {venda.pedido_ml} ({venda.origem_envio}): peças "
                               f"{', '.join(map(str, ids))}, condição {dados['condicao']}, "
                               f"motivo: {dados['motivo']}",
                      ip=ip)
        for peca_id in bloqueadas:
            registrar_log(sessao, "auditoria", "peca_bloqueada", nivel="aviso", usuario_id=ator.id,
                          entidade="pecas", entidade_id=peca_id,
                          detalhes=f"segundo retorno (pedido {venda.pedido_ml}): possível dano "
                                   "ou incompatibilidade (RN18)", ip=ip)
        return {"pecas": ids, "bloqueadas": bloqueadas}
