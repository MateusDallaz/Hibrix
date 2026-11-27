"""
Regras das contas do Mercado Livre (aba Contas do ML da T07, RN31 a RN33, RN41).

Nesta etapa a conta é só cadastrada (apelido e número da conta), para que a
importação por planilha possa exigir a conta de origem (RN31). A conexão
pela API, com os tokens, entra no RF06.

- RN33: a mesma conta (seller_id) não pode ser cadastrada duas vezes.
- Apelido também é único, para não confundir as contas na tela.
- Depois de conectada (com token), o número da conta não muda mais: o token
  pertence àquela conta, e trocar o número ligaria o token à conta errada.
- Conta com vendas não é excluída, só inativada (mesma ideia da RN04).
  Conta inativa não aparece para importar nem para cadastrar venda.
- RN41/RN52: os tokens nunca vão para o log nem para a tela.
"""
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.database import transacao
from app.models import ContaML
from app.services.erros import ErroNegocio, RegistroNaoEncontrado
from app.services.log_service import aplicar_mudancas, registrar_log
from app.validations.administracao import validar_conta_ml

MSG_CORRIJA = "Confira os campos destacados."
MSG_REPETIDA = "Esta conta do ML já está cadastrada (RN33)."


def listar_contas():
    with transacao() as sessao:
        return sessao.query(ContaML).order_by(ContaML.apelido).all()


def buscar_conta(sessao, conta_id):
    conta = sessao.get(ContaML, conta_id)
    if conta is None:
        raise RegistroNaoEncontrado("Conta do ML não encontrada.")
    return conta


def obter_conta(conta_id):
    with transacao() as sessao:
        return buscar_conta(sessao, conta_id)


def conferir_repetidas(sessao, dados, conta_id):
    """Apelido e seller_id não podem repetir (ignora a própria conta na edição)."""
    erros = {}
    outras = sessao.query(ContaML)
    if conta_id:
        outras = outras.filter(ContaML.id != conta_id)
    if outras.filter(func.lower(ContaML.apelido) == dados["apelido"].lower()).first():
        erros["apelido"] = "Já existe uma conta com este apelido."
    if outras.filter(ContaML.seller_id == dados["seller_id"]).first():
        erros["seller_id"] = MSG_REPETIDA
    return erros


def salvar_conta(formulario, usuario, ip, conta_id=None):
    """Cria (conta_id vazio) ou edita uma conta."""
    dados, erros = validar_conta_ml(formulario.get("apelido"), formulario.get("seller_id"))
    if erros:
        raise ErroNegocio(MSG_CORRIJA, erros)

    try:
        with transacao() as sessao:
            erros = conferir_repetidas(sessao, dados, conta_id)
            if erros:
                raise ErroNegocio(MSG_CORRIJA, erros)

            if conta_id:
                conta = buscar_conta(sessao, conta_id)
                if conta.access_token and conta.seller_id != dados["seller_id"]:
                    raise ErroNegocio(MSG_CORRIJA, {
                        "seller_id": "A conta já está conectada ao ML; o número não pode mudar."})
                mudancas = aplicar_mudancas(conta, dados)  # só apelido e seller_id
                if not mudancas:
                    return conta
                acao = "conta_ml_editada"
            else:
                conta = ContaML(ativa=True, usuario_id=usuario.id, **dados)
                sessao.add(conta)
                sessao.flush()
                mudancas = f"apelido: {conta.apelido}, conta {conta.seller_id}"
                acao = "conta_ml_criada"

            registrar_log(sessao, "auditoria", acao, usuario_id=usuario.id,
                          entidade="contas_ml", entidade_id=conta.id, detalhes=mudancas, ip=ip)
            return conta
    except IntegrityError:
        # Segunda barreira: o UNIQUE do banco (duas pessoas salvando ao mesmo tempo)
        raise ErroNegocio(MSG_CORRIJA, {"seller_id": MSG_REPETIDA})


def alterar_situacao_conta(conta_id, ativa, usuario, ip):
    """Inativa ou reativa. As vendas da conta continuam como estão."""
    with transacao() as sessao:
        conta = buscar_conta(sessao, conta_id)
        if conta.ativa == ativa:
            return conta
        conta.ativa = ativa
        registrar_log(sessao, "auditoria", "conta_ml_reativada" if ativa else "conta_ml_inativada",
                      usuario_id=usuario.id, entidade="contas_ml", entidade_id=conta.id,
                      detalhes=f"apelido: {conta.apelido}", ip=ip)
        return conta
