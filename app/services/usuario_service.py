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
"""
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.database import transacao
from app.dependencias import nivel_abaixo
from app.models import Perfil, Usuario
from app.security import gerar_hash_senha
from app.services.erros import AcessoNegado, ErroNegocio, RegistroNaoEncontrado
from app.services.log_service import aplicar_mudancas, registrar_log
from app.validations.administracao import validar_usuario

MSG_CORRIJA = "Confira os campos destacados."
MSG_NIVEL = "Você só pode gerenciar usuários de perfis de nível abaixo do seu."


def listar_usuarios():
    with transacao() as sessao:
        return (
            sessao.query(Usuario)
            .options(joinedload(Usuario.perfil))
            .order_by(Usuario.nome)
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
    """RN43: o perfil do alvo precisa estar abaixo do nível de quem age."""
    if not nivel_abaixo(ator, alvo.perfil.nivel):
        raise AcessoNegado(MSG_NIVEL)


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
                conferir_pode_gerenciar(ator, alvo)

            # Perfil escolhido: existe, está abaixo do meu nível (RN42/RN43) e ativo
            if dados["perfil_id"]:
                perfil = sessao.get(Perfil, dados["perfil_id"])
                if perfil is None:
                    erros["perfil_id"] = "Perfil não encontrado."
                elif not nivel_abaixo(ator, perfil.nivel):
                    erros["perfil_id"] = "Você só pode atribuir perfis de nível abaixo do seu."
                elif not perfil.ativo and (alvo is None or alvo.perfil_id != perfil.id):
                    erros["perfil_id"] = "Este perfil está inativo."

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
    """Inativa ou reativa (RN29). A regra de nível vale aqui também (RN43)."""
    with transacao() as sessao:
        alvo = buscar_usuario(sessao, usuario_id)
        conferir_pode_gerenciar(ator, alvo)
        if alvo.ativo == ativo:
            return alvo
        alvo.ativo = ativo
        registrar_log(sessao, "auditoria", "usuario_reativado" if ativo else "usuario_inativado",
                      usuario_id=ator.id, entidade="usuarios", entidade_id=alvo.id,
                      detalhes=alvo.email, ip=ip)
        return alvo
