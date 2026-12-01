"""
Importação das vendas por planilha e histórico de importações (RF07, RF15).

Regras seguidas:
- RN31: a importação exige escolher a conta do ML (ativa) de onde veio a planilha.
- RN21: falta coluna obrigatória → o arquivo inteiro é rejeitado
  (planilha_vendas_ml.py). Linha com dado inválido → ignorada e listada no
  relatório com o motivo; as demais entram.
- RN06: pedido já cadastrado não é duplicado. Se a planilha diz que a venda
  foi cancelada no ML, o status é atualizado (cancelada, liberando as peças,
  RN14). O número da linha é comparado com o pedido e com o pacote (pack_id).
- RN07: SKU sem produto → drop, sinalizada "SKU sem cadastro" (no cruzamento).
- RN22: tudo numa transação só. Se der erro no meio, nada é gravado.
- Depois de gravar, roda a reserva para o próximo dia de coleta (RF09),
  como a venda manual já faz.
- RN52: o relatório guarda só linha, pedido, SKU e motivo. Nada de comprador.
"""
from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from app.database import transacao
from app.datas import agora
from app.models import ContaML, Importacao, Usuario, Venda
from app.services import cruzamento_service, venda_service
from app.services.coleta_service import proximo_dia_coleta
from app.services.erros import ErroNegocio
from app.services.log_service import registrar_log
from app.services.planilha_vendas_ml import AVISO_DADOS_INCOMPLETOS, converter_data_hora, ler_planilha_vendas
from app.validations.cadastros import validar_codigo
from app.validations.vendas import QUANTIDADE_MAXIMA, converter_numero_ml


# ===========================================================================
# VALIDAÇÃO DE CADA LINHA
# ===========================================================================
def validar_linha(lida):
    """
    Confere os campos de uma linha a importar. Devolve (dados, motivo):
    dados prontos para criar a Venda, ou motivo do erro (texto).
    """
    pedido, erro = converter_numero_ml(lida["pedido"], True, "número da venda")
    if erro:
        return None, erro

    sku, erro = validar_codigo(lida["sku"], "SKU")
    if erro:
        return None, erro.replace("Informe o SKU.", "venda sem SKU")

    unidades = lida["unidades"]
    if not (unidades.isascii() and unidades.isdigit()) or int(unidades) < 1:
        return None, f"unidades inválidas (\"{unidades}\")"
    if int(unidades) > QUANTIDADE_MAXIMA:
        return None, f"unidades acima do limite ({QUANTIDADE_MAXIMA})"

    data_venda = converter_data_hora(lida["data_venda"])
    if data_venda is None:
        return None, f"data da venda inválida (\"{lida['data_venda']}\")"

    if lida["data_limite"] < data_venda.date():  # RN11
        return None, "data limite anterior à data da venda (RN11)"

    return {
        "pedido_ml": pedido,
        # Na planilha, a linha de um pacote traz o número do pacote: guardamos
        # nos dois campos, assim a API (que traz pedido e pacote) não duplica (RN06)
        "pack_id": pedido if lida["pacote"] else None,
        "sku_venda": sku,
        "quantidade": int(unidades),
        "data_venda": data_venda,
        "data_limite_envio": lida["data_limite"],
    }, None


def vendas_com_numero(sessao, numero):
    """RN06: vendas cujo pedido OU pacote é este número (um pacote pode ter várias)."""
    return (
        sessao.query(Venda)
        .options(joinedload(Venda.alocacoes))
        .filter(or_(Venda.pedido_ml == numero, Venda.pack_id == numero))
        .all()
    )


# ===========================================================================
# IMPORTAÇÃO
# ===========================================================================
def importar_planilha(conteudo, nome_arquivo, conta_id, ator, ip):
    """
    Lê a planilha e grava tudo numa transação. Devolve um resumo para a tela:
        {"importadas", "canceladas", "ignoradas", "interno", "drop", "sem_cadastro",
         "importacao_id", "aviso_ml"}
    aviso_ml = True quando o ML avisou que o relatório veio com dados faltando.
    Erros que impedem a importação inteira (conta, formato, coluna) → ErroNegocio.
    """
    if not conta_id:
        raise ErroNegocio("Escolha de qual conta do ML é a planilha (RN31).", {"conta_ml_id": "Escolha a conta."})
    if not conteudo:
        raise ErroNegocio("Escolha o arquivo da planilha.", {"arquivo": "Escolha o arquivo."})

    # Lê antes de abrir a transação: se o arquivo for rejeitado, nem toca no banco
    data_relatorio, linhas, tem_aviso = ler_planilha_vendas(conteudo, nome_arquivo)

    with transacao() as sessao:
        conta = sessao.get(ContaML, conta_id)
        if conta is None or not conta.ativa:
            raise ErroNegocio("Conta do ML não encontrada ou inativa.", {"conta_ml_id": "Escolha uma conta ativa."})

        importacao = Importacao(origem="planilha", conta_ml_id=conta.id, usuario_id=ator.id,
                                data_hora=agora())  # horário de Brasília (app/datas.py)
        sessao.add(importacao)
        sessao.flush()  # precisa do id para ligar as vendas

        importadas, canceladas, ignoradas = 0, [], []
        vistos = set()  # números já lidos neste arquivo

        def ignorar(lida, motivo):
            ignoradas.append(f"Linha {lida['numero_linha']} · venda {lida['pedido'] or '—'} · "
                             f"SKU {lida['sku'] or '—'}: {motivo}")

        for lida in linhas:
            if lida["acao"] == "ignorar":
                ignorar(lida, lida["motivo"])
                continue

            numero, erro = converter_numero_ml(lida["pedido"], True, "número da venda")
            if erro:
                ignorar(lida, erro)
                continue
            if numero in vistos:
                ignorar(lida, "número repetido nesta planilha (pacote com mais de um produto? "
                              "cadastre os outros itens pela venda manual)")
                continue
            vistos.add(numero)

            existentes = vendas_com_numero(sessao, numero)
            outra_conta = [v for v in existentes if v.conta_ml_id not in (None, conta.id)]
            if outra_conta:
                ignorar(lida, "esta venda está cadastrada em outra conta do ML. Confira a conta escolhida.")
                continue

            # ----- Venda cancelada no ML -----
            if lida["acao"] == "cancelar":
                if not existentes:
                    ignorar(lida, "cancelada no ML e nunca cadastrada no Hibrix")
                    continue
                for venda in existentes:
                    if venda_service.pode_cancelar(venda):
                        venda_service.cancelar_na_sessao(sessao, venda, ator, ip, "cancelada no ML, via planilha")
                        canceladas.append(f"Linha {lida['numero_linha']} · venda {venda.pedido_ml}: cancelada")
                    elif venda.status != "cancelada":
                        ignorar(lida, f"cancelada no ML, mas no Hibrix já está {venda.status}; confira")
                continue

            # ----- Venda a enviar -----
            if existentes:
                continue  # RN06: já cadastrada; não duplica e não entra no relatório de erros

            dados, motivo = validar_linha(lida)
            if motivo:
                ignorar(lida, motivo)
                continue

            produto = cruzamento_service.encontrar_produto(sessao, dados["sku_venda"])  # RN07
            sessao.add(Venda(canal="ml", status="pendente", origem_envio="a_definir",
                             produto_id=produto.id if produto else None,
                             importacao_id=importacao.id, conta_ml_id=conta.id,
                             usuario_id=ator.id, **dados))
            importadas += 1

        sessao.flush()  # as vendas novas precisam estar no banco para o cruzamento
        reserva = cruzamento_service.reservar_vendas(sessao, proximo_dia_coleta())

        importacao.qtd_importadas = importadas
        importacao.qtd_ignoradas = len(ignoradas)
        partes = []
        if tem_aviso:  # fica guardado no relatório do histórico (RF15)
            partes.append("Aviso: " + AVISO_DADOS_INCOMPLETOS)
        if canceladas:
            partes.append("Atualizadas:\n" + "\n".join(canceladas))
        if ignoradas:
            partes.append("Ignoradas:\n" + "\n".join(ignoradas))
        importacao.relatorio = "\n\n".join(partes) or None

        registrar_log(sessao, "auditoria", "vendas_importadas", usuario_id=ator.id,
                      entidade="importacoes", entidade_id=importacao.id,
                      detalhes=f"planilha da conta {conta.apelido}, relatório de "
                               f"{data_relatorio:%d/%m/%Y}: {importadas} importadas, "
                               f"{len(canceladas)} canceladas, {len(ignoradas)} ignoradas",
                      ip=ip)

        return {"importadas": importadas, "canceladas": len(canceladas),
                "ignoradas": len(ignoradas), "importacao_id": importacao.id,
                "aviso_ml": tem_aviso, **reserva}


# ===========================================================================
# HISTÓRICO (RF15)
# ===========================================================================
def listar_importacoes(limite=30):
    """Últimas importações (planilha, manual e, no futuro, API), da mais nova para a mais antiga."""
    with transacao() as sessao:
        return (
            sessao.query(Importacao, ContaML.apelido, Usuario.nome)
            .outerjoin(ContaML, Importacao.conta_ml_id == ContaML.id)
            .join(Usuario, Importacao.usuario_id == Usuario.id)
            .order_by(Importacao.data_hora.desc(), Importacao.id.desc())
            .limit(limite)
            .all()
        )
