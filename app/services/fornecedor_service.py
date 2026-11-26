"""
Regras dos fornecedores (RF02, RN04).

- Nome obrigatório e único (sem diferenciar maiúsculas: "Ymax" = "YMAX").
- RN04: fornecedor com produtos não é excluído, só inativado.
  Sem nenhum produto (cadastrado por engano), pode ser excluído.
- Toda alteração grava o log de auditoria na mesma transação (RN51, RN53).
"""
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.database import transacao
from app.models import Fornecedor, Produto
from app.services.erros import ErroNegocio, RegistroNaoEncontrado
from app.services.log_service import aplicar_mudancas, registrar_log
from app.validations.cadastros import validar_fornecedor

MSG_CORRIJA = "Confira os campos destacados."


def listar_fornecedores():
    """Todos os fornecedores, com os produtos carregados (para mostrar a quantidade)."""
    with transacao() as sessao:
        return (
            sessao.query(Fornecedor)
            .options(selectinload(Fornecedor.produtos))
            .order_by(Fornecedor.nome)
            .all()
        )


def buscar_fornecedor(sessao, fornecedor_id):
    fornecedor = sessao.get(Fornecedor, fornecedor_id)
    if fornecedor is None:
        raise RegistroNaoEncontrado("Fornecedor não encontrado.")
    return fornecedor


def obter_fornecedor(fornecedor_id):
    with transacao() as sessao:
        return buscar_fornecedor(sessao, fornecedor_id)


def salvar_fornecedor(nome, contato, usuario, ip, fornecedor_id=None):
    """Cria (fornecedor_id vazio) ou edita um fornecedor."""
    dados, erros = validar_fornecedor(nome, contato)
    if erros:
        raise ErroNegocio(MSG_CORRIJA, erros)

    try:
        with transacao() as sessao:
            # Nome repetido? (ignora o próprio fornecedor quando é edição)
            repetido = sessao.query(Fornecedor).filter(
                func.lower(Fornecedor.nome) == dados["nome"].lower())
            if fornecedor_id:
                repetido = repetido.filter(Fornecedor.id != fornecedor_id)
            if repetido.first():
                raise ErroNegocio(MSG_CORRIJA, {"nome": "Já existe um fornecedor com este nome."})

            if fornecedor_id:
                fornecedor = buscar_fornecedor(sessao, fornecedor_id)
                mudancas = aplicar_mudancas(fornecedor, dados)
                if not mudancas:
                    return fornecedor  # nada mudou: não grava nem registra log
                acao = "fornecedor_editado"
            else:
                fornecedor = Fornecedor(ativo=True, **dados)
                sessao.add(fornecedor)
                sessao.flush()  # faz o INSERT agora para o fornecedor ganhar um id
                mudancas = f"nome: {fornecedor.nome}"
                acao = "fornecedor_criado"

            registrar_log(sessao, "auditoria", acao, usuario_id=usuario.id,
                          entidade="fornecedores", entidade_id=fornecedor.id,
                          detalhes=mudancas, ip=ip)
            return fornecedor
    except IntegrityError:
        # Segunda barreira: o UNIQUE do banco pega o caso raro de duas pessoas
        # salvarem o mesmo nome ao mesmo tempo
        raise ErroNegocio(MSG_CORRIJA, {"nome": "Já existe um fornecedor com este nome."})


def alterar_situacao_fornecedor(fornecedor_id, ativo, usuario, ip):
    """Inativa ou reativa (RN04). Os produtos dele continuam como estão."""
    with transacao() as sessao:
        fornecedor = buscar_fornecedor(sessao, fornecedor_id)
        if fornecedor.ativo == ativo:
            return fornecedor
        fornecedor.ativo = ativo
        registrar_log(sessao, "auditoria",
                      "fornecedor_reativado" if ativo else "fornecedor_inativado",
                      usuario_id=usuario.id, entidade="fornecedores",
                      entidade_id=fornecedor.id, detalhes=f"nome: {fornecedor.nome}", ip=ip)
        return fornecedor


def excluir_fornecedor(fornecedor_id, usuario, ip):
    """RN04: só exclui se não tiver nenhum produto; senão, orienta a inativar."""
    with transacao() as sessao:
        fornecedor = buscar_fornecedor(sessao, fornecedor_id)
        tem_produtos = sessao.query(Produto.id).filter(
            Produto.fornecedor_id == fornecedor_id).first() is not None
        if tem_produtos:
            raise ErroNegocio(
                f"O fornecedor {fornecedor.nome} tem produtos cadastrados e não pode ser "
                "excluído. Use \"Inativar\" para que ele não receba novos produtos.")

        nome = fornecedor.nome
        sessao.delete(fornecedor)
        registrar_log(sessao, "auditoria", "fornecedor_excluido", usuario_id=usuario.id,
                      entidade="fornecedores", entidade_id=fornecedor_id,
                      detalhes=f"nome: {nome}", ip=ip)
        return nome
