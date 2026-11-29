"""
Regras de login (RF01, RN29, RN40, RN49).

- RN40: a senha é conferida pelo hash PBKDF2 (app/security.py).
- RN29: usuário inativo não entra. Também barramos perfil inativo.
- Autocadastro: usuário ativo SEM perfil está aguardando aprovação. Com a
  senha certa ele recebe um aviso próprio (log de acesso "login_pendente",
  que não conta para o bloqueio da RN49). Com a senha errada, nada muda:
  mensagem genérica e "login_falha". Cadastro recusado (inativo) também
  recebe a mensagem genérica, como qualquer usuário inativo.
- RN49: 5 erros em 15 minutos bloqueiam o e-mail por 15 minutos.
- A mensagem de erro é genérica: nunca dizemos se o e-mail existe ou se
  só a senha está errada. Isso impede alguém de descobrir quais e-mails
  estão cadastrados testando um por um. O motivo real vai só para o log.
"""
from datetime import timedelta

from sqlalchemy.orm import joinedload

from app.database import transacao
from app.datas import agora as agora_brasilia
from app.models import Log, Usuario
from app.security import gerar_hash_senha, verificar_senha
from app.services.log_service import registrar_log
from app.validations.usuario import TAMANHO_MAX_EMAIL, normalizar_email

MAX_TENTATIVAS = 5                    # RN49
JANELA_TENTATIVAS = timedelta(minutes=15)
TEMPO_BLOQUEIO = timedelta(minutes=15)

MSG_LOGIN_INVALIDO = "E-mail ou senha inválidos."
MSG_LOGIN_BLOQUEADO = "Muitas tentativas sem sucesso. Aguarde 15 minutos e tente novamente."
MSG_CADASTRO_PENDENTE = "Seu cadastro ainda está aguardando aprovação."

# Hash de uma senha qualquer, usado quando o e-mail não existe. Conferimos a
# senha digitada contra ele só para gastar o mesmo tempo de um login real.
# Sem isso, a resposta para e-mail inexistente seria bem mais rápida, e pelo
# tempo daria para descobrir quais e-mails estão cadastrados.
HASH_FALSO = gerar_hash_senha("hash-falso-so-para-igualar-o-tempo")


class ErroLogin(Exception):
    """Login recusado. A mensagem (str(erro)) pode ser mostrada na tela."""


def email_bloqueado(sessao, email, agora) -> bool:
    """
    RN49: o e-mail está bloqueado se as 5 últimas falhas aconteceram dentro
    de 15 minutos E a mais recente delas foi há menos de 15 minutos.
    """
    falhas = (
        sessao.query(Log.data_hora)
        .filter(Log.acao == "login_falha", Log.email_tentado == email)
        .order_by(Log.data_hora.desc())
        .limit(MAX_TENTATIVAS)
        .all()
    )
    if len(falhas) < MAX_TENTATIVAS:
        return False

    falha_mais_recente = falhas[0].data_hora
    quinta_falha = falhas[-1].data_hora  # a mais antiga das 5
    if falha_mais_recente - quinta_falha > JANELA_TENTATIVAS:
        return False  # os 5 erros foram espalhados em mais de 15 minutos
    return agora < falha_mais_recente + TEMPO_BLOQUEIO


def autenticar(email: str, senha: str, ip: str) -> Usuario:
    """
    Confere e-mail e senha. Devolve o usuário se der certo; senão lança
    ErroLogin com a mensagem genérica. Toda tentativa vai para o log.
    """
    # Corta no tamanho da coluna para um e-mail gigante não quebrar o INSERT do log
    email = normalizar_email(email)[:TAMANHO_MAX_EMAIL]
    agora = agora_brasilia()  # mesmo relógio usado na hora do log

    with transacao() as sessao:
        if email_bloqueado(sessao, email, agora):
            # Tentativa durante o bloqueio: registra, mas NÃO conta como nova
            # falha (senão o bloqueio nunca terminaria)
            registrar_log(sessao, "seguranca", "login_bloqueado", nivel="critico",
                          email_tentado=email, ip=ip)
            mensagem = MSG_LOGIN_BLOQUEADO
        else:
            usuario = (
                sessao.query(Usuario)
                .options(joinedload(Usuario.perfil))  # já traz o perfil junto
                .filter(Usuario.email == email)
                .first()
            )
            hash_salvo = usuario.senha_hash if usuario else HASH_FALSO
            senha_correta = verificar_senha(senha, hash_salvo)

            senha_e_usuario_ok = usuario and senha_correta and usuario.ativo

            if senha_e_usuario_ok and usuario.perfil is None:
                # Autocadastro ainda não aprovado. Só chega aqui quem sabe a
                # senha, então dizer o motivo não revela e-mails a ninguém.
                registrar_log(sessao, "acesso", "login_pendente", usuario_id=usuario.id,
                              email_tentado=email, detalhes="cadastro aguardando aprovação", ip=ip)
                mensagem = MSG_CADASTRO_PENDENTE

            elif senha_e_usuario_ok and usuario.perfil.ativo:
                registrar_log(sessao, "acesso", "login_ok", usuario_id=usuario.id,
                              email_tentado=email, ip=ip)
                return usuario  # sair do "with" normalmente faz o commit do log

            else:
                # Motivo real só no log (nunca a senha digitada, RN52)
                if usuario is None:
                    motivo = "e-mail não cadastrado"
                elif not senha_correta:
                    motivo = "senha incorreta"
                else:
                    motivo = "usuário ou perfil inativo"
                registrar_log(sessao, "seguranca", "login_falha", nivel="aviso",
                              usuario_id=usuario.id if usuario else None,
                              email_tentado=email, detalhes=motivo, ip=ip)
                mensagem = MSG_LOGIN_INVALIDO

    # O erro é lançado FORA do "with": se fosse lançado dentro, o transacao()
    # faria rollback e o log da tentativa errada se perderia.
    raise ErroLogin(mensagem)
