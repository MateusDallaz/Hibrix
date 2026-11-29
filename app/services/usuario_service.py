"""
Regras dos usuários (RF17, RN29, RN40, RN42, RN43, RN48).

- RN43: só se gerencia usuário de nível ABAIXO do seu, e só se atribui perfil
  de nível abaixo do seu. Por isso ninguém mexe no próprio usuário nem no
  Desenvolvedor, e ninguém recebe o perfil Desenvolvedor pela tela (RN42).
- RN29: usuário inativo não faz login (conferido no auth_service) e perde a
  sessão aberta na próxima página que abrir (dependencias.usuario_logado).
- RN40/RN48: a senha é validada e gravada só como hash. Na edição, senha em
  branco mantém a atual.
- RN52: a senha (nem o hash) nunca vai para o log; só "senha alterada".
- Autocadastro (cadastro_service): o usuário chega sem perfil. Ativo e sem
  perfil = aguardando aprovação; inativo e sem perfil = recusado. Quem tem
  "gerenciar usuários" aprova (dá um perfil) ou recusa (inativa, nunca apaga).
  Na aprovação vale a mesma RN43: só perfil de nível abaixo do seu. Então o
  Administrador aprova como Vendedor, e só o Desenvolvedor aprova como Administrador.
"""
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.database import transacao
from app.dependencias import nivel_abaixo
from app.models import Perfil, Usuario
from app.security import gerar_hash_senha
from app.services.erros import AcessoNegado, ErroNegocio, RegistroNaoEncontrado
from app.services.log_service import aplicar_mudancas, registrar_log
from app.validations.administracao import validar_usuario
from app.validations.cadastros import converter_id

MSG_CORRIJA = "Confira os campos destacados."
MSG_NIVEL = "Você só pode gerenciar usuários de perfis de nível abaixo do seu."


def listar_usuarios():
    """
    Tabela "Usuários": todos, menos os cadastros aguardando aprovação, que
    aparecem no cartão "Cadastros pendentes" (listar_pendentes). Os recusados
    (inativos sem perfil) ficam aqui, para poderem ser reativados.
    """
    with transacao() as sessao:
        return (
            sessao.query(Usuario)
            .options(joinedload(Usuario.perfil))
            .filter(or_(Usuario.perfil_id.isnot(None), Usuario.ativo.is_(False)))
            .order_by(Usuario.nome)
            .all()
        )


def listar_pendentes():
    """Cartão "Cadastros pendentes": ativos e sem perfil, os mais antigos primeiro."""
    with transacao() as sessao:
        return (
            sessao.query(Usuario)
            .filter(Usuario.perfil_id.is_(None), Usuario.ativo.is_(True))
            .order_by(Usuario.criado_em, Usuario.id)
            .all()
        )


def buscar_usuario(sessao, usuario_id):
    usuario = (
        sessao.query(Usuario).options(joinedload(Usuario.perfil))
        .filter(Usuario.id == usuario_id).first()
    )
    if usuario is None:
        raise RegistroNaoEncontrado("Usuário não encontrado.")
    return usuario


def obter_usuario(usuario_id):
    with transacao() as sessao:
        return buscar_usuario(sessao, usuario_id)


def conferir_pode_gerenciar(ator, alvo):
    """
    RN43: o perfil do alvo precisa estar abaixo do nível de quem age.
    Usuário sem perfil (autocadastro) não tem nível nenhum: fica abaixo de
    todos, e quem tem "gerenciar usuários" pode aprovar, recusar ou reativar.
    A RN43 entra no perfil escolhido (conferir_perfil_atribuivel).
    """
    if alvo.perfil is not None and not nivel_abaixo(ator, alvo.perfil.nivel):
        raise AcessoNegado(MSG_NIVEL)


def conferir_perfil_atribuivel(sessao, ator, perfil_id, perfil_atual_id=None):
    """
    Perfil que vai ser dado a um usuário (criar, editar ou aprovar cadastro):
    precisa existir, estar abaixo do nível de quem age (RN42/RN43) e estar
    ativo. Na edição, o usuário pode continuar no perfil atual mesmo que ele
    tenha sido inativado (perfil_atual_id).
    Devolve (perfil, erro); erro é None quando está tudo certo.
    """
    perfil = sessao.get(Perfil, perfil_id)
    if perfil is None:
        return None, "Perfil não encontrado."
    if not nivel_abaixo(ator, perfil.nivel):
        return perfil, "Você só pode atribuir perfis de nível abaixo do seu."
    if not perfil.ativo and perfil.id != perfil_atual_id:
        return perfil, "Este perfil está inativo."
    return perfil, None


def salvar_usuario(formulario, ator, ip, usuario_id=None):
    """Cria (usuario_id vazio) ou edita um usuário."""
    dados, erros = validar_usuario(
        formulario.get("nome"), formulario.get("email"), formulario.get("senha"),
        formulario.get("perfil_id"), senha_obrigatoria=not usuario_id)
    senha = dados.pop("senha")  # a senha não vai para aplicar_mudancas (RN52)

    try:
        with transacao() as sessao:
            alvo = None
            if usuario_id:
                alvo = buscar_usuario(sessao, usuario_id)
                if alvo.perfil is None:
                    # Autocadastro: o perfil é dado pelo botão Aprovar, não pela edição
                    raise ErroNegocio('Este usuário não tem perfil. Use "Aprovar" em '
                                      '"Cadastros pendentes" (ou "Reativar", se foi recusado).')
                conferir_pode_gerenciar(ator, alvo)

            # Perfil escolhido: existe, está abaixo do meu nível (RN42/RN43) e ativo
            if dados["perfil_id"]:
                perfil, erro = conferir_perfil_atribuivel(
                    sessao, ator, dados["perfil_id"], alvo.perfil_id if alvo else None)
                if erro:
                    erros["perfil_id"] = erro

            # E-mail único (já vem normalizado em minúsculas)
            if dados["email"]:
                repetido = sessao.query(Usuario).filter(Usuario.email == dados["email"])
                if usuario_id:
                    repetido = repetido.filter(Usuario.id != usuario_id)
                if repetido.first():
                    erros["email"] = "Já existe um usuário com este e-mail."

            if erros:
                raise ErroNegocio(MSG_CORRIJA, erros)

            if alvo is None:
                alvo = Usuario(ativo=True, senha_hash=gerar_hash_senha(senha), **dados)
                sessao.add(alvo)
                sessao.flush()  # INSERT agora, para ter o id no log
                acao = "usuario_criado"
                detalhes = f"{alvo.nome} <{alvo.email}>, perfil {perfil.nome}"
            else:
                acao = "usuario_editado"
                perfil_antigo = alvo.perfil.nome
                mudancas = []
                texto = aplicar_mudancas(alvo, {"nome": dados["nome"], "email": dados["email"]})
                if texto:
                    mudancas.append(texto)
                if alvo.perfil_id != dados["perfil_id"]:
                    alvo.perfil_id = dados["perfil_id"]
                    mudancas.append(f"perfil: {perfil_antigo} → {perfil.nome}")
                if senha:
                    alvo.senha_hash = gerar_hash_senha(senha)
                    mudancas.append("senha alterada")  # nunca o valor (RN52)
                if not mudancas:
                    return alvo
                detalhes = "; ".join(mudancas)

            registrar_log(sessao, "auditoria", acao, usuario_id=ator.id, entidade="usuarios",
                          entidade_id=alvo.id, detalhes=detalhes, ip=ip)
            return alvo
    except IntegrityError:
        raise ErroNegocio(MSG_CORRIJA, {"email": "Já existe um usuário com este e-mail."})


def alterar_situacao_usuario(usuario_id, ativo, ator, ip):
    """
    Inativa ou reativa (RN29). A regra de nível vale aqui também (RN43).
    Reativar um cadastro recusado (sem perfil) o devolve para "Cadastros pendentes".
    """
    with transacao() as sessao:
        alvo = buscar_usuario(sessao, usuario_id)
        conferir_pode_gerenciar(ator, alvo)
        if alvo.ativo == ativo:
            return alvo
        alvo.ativo = ativo
        registrar_log(sessao, "auditoria", "usuario_reativado" if ativo else "usuario_inativado",
                      usuario_id=ator.id, entidade="usuarios", entidade_id=alvo.id,
                      detalhes=alvo.email + ("" if alvo.perfil else " (sem perfil: aguardando aprovação)"),
                      ip=ip)
        return alvo


# ===========================================================================
# CADASTROS PENDENTES (autocadastro, criado em cadastro_service)
# ===========================================================================
def buscar_pendente(sessao, usuario_id):
    """O usuário precisa existir e ainda estar aguardando (ativo e sem perfil)."""
    alvo = buscar_usuario(sessao, usuario_id)
    if alvo.perfil_id is not None or not alvo.ativo:
        raise ErroNegocio(f"O cadastro de {alvo.nome} não está mais aguardando aprovação.")
    return alvo


def aprovar_cadastro(usuario_id, perfil_id, ator, ip):
    """
    Dá um perfil ao cadastro pendente. A partir daí ele consegue entrar.
    O perfil passa pela mesma conferência do cadastro normal (RN42/RN43):
    um Administrador que tente aprovar como Administrador recebe o erro.
    """
    with transacao() as sessao:
        alvo = buscar_pendente(sessao, usuario_id)
        conferir_pode_gerenciar(ator, alvo)

        perfil_id = converter_id(perfil_id)
        if perfil_id is None:
            raise ErroNegocio(f"Escolha o perfil para aprovar o cadastro de {alvo.nome}.")
        perfil, erro = conferir_perfil_atribuivel(sessao, ator, perfil_id)
        if erro:
            raise ErroNegocio(f"Cadastro de {alvo.nome} não aprovado: {erro}")

        alvo.perfil_id = perfil.id
        # A aprovação e o log vão no mesmo commit (RN22, RN53)
        registrar_log(sessao, "auditoria", "cadastro_aprovado", usuario_id=ator.id,
                      entidade="usuarios", entidade_id=alvo.id,
                      detalhes=f"{alvo.nome} <{alvo.email}> aprovado com o perfil {perfil.nome} "
                               f"por {ator.nome}", ip=ip)
        return alvo, perfil


def recusar_cadastro(usuario_id, ator, ip):
    """
    Recusa = inativa (nunca apaga): o registro e o log do pedido ficam no
    histórico (RN04, RN50). Sem perfil e inativo, ele não entra; se a recusa
    foi engano, "Reativar" na tabela de usuários o devolve para os pendentes.
    """
    with transacao() as sessao:
        alvo = buscar_pendente(sessao, usuario_id)
        conferir_pode_gerenciar(ator, alvo)
        alvo.ativo = False
        registrar_log(sessao, "auditoria", "cadastro_recusado", usuario_id=ator.id,
                      entidade="usuarios", entidade_id=alvo.id,
                      detalhes=f"{alvo.nome} <{alvo.email}> recusado por {ator.nome}", ip=ip)
        return alvo
