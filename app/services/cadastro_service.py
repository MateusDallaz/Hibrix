"""
Autocadastro: a tela pública /cadastro, em que a pessoa pede o próprio acesso.

Como funciona:
- O usuário é criado ativo e SEM perfil (perfil_id vazio). Sem perfil ele não
  tem nenhuma permissão e não consegue entrar (auth_service e
  dependencias.usuario_logado). Quem dá o perfil é um administrador, na aba
  Usuários (usuario_service.aprovar_cadastro).
- A senha segue a mesma regra e o mesmo hash dos outros usuários (RN48, RN40).
- E-mail repetido: a resposta é a MESMA de um cadastro novo, e nada é criado.
  Assim a tela pública não serve para descobrir quais e-mails têm conta (mesmo
  motivo da mensagem genérica do login, RN49). O caso fica registrado no log.
- Limite contra abuso: no máximo 3 pedidos por IP em 1 hora, contados na
  tabela de logs (como a RN49 conta os erros de login). Passou disso, a pessoa
  vê uma mensagem genérica e a tentativa vai para o log de segurança.
- RN52: a senha nunca vai para o log; só e-mail e IP.
"""
from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.database import transacao
from app.datas import agora
from app.models import Log, Usuario
from app.security import gerar_hash_senha
from app.services.erros import ErroNegocio
from app.services.log_service import registrar_log
from app.validations.administracao import validar_autocadastro

MAX_CADASTROS_POR_IP = 3
JANELA_CADASTROS = timedelta(hours=1)

MSG_CORRIJA = "Confira os campos destacados."
MSG_ENVIADO = "Cadastro enviado. Aguarde a aprovação de um administrador."
MSG_LIMITE = "Não foi possível enviar o cadastro agora. Tente novamente mais tarde."


def passou_do_limite(sessao, ip) -> bool:
    """
    Conta os pedidos de cadastro deste IP na última hora. Contam os logs
    "cadastro_solicitado", inclusive os de e-mail repetido (senão daria para
    testar e-mails sem limite).
    """
    pedidos = (
        sessao.query(func.count(Log.id))
        .filter(Log.acao == "cadastro_solicitado",
                Log.ip == ip,
                Log.data_hora >= agora() - JANELA_CADASTROS)
        .scalar()
    )
    return pedidos >= MAX_CADASTROS_POR_IP


def solicitar_cadastro(formulario, ip):
    """
    Recebe o formulário da tela /cadastro (nome, email, senha, confirmacao).
    Deu certo (ou e-mail repetido): não devolve nada; a rota mostra MSG_ENVIADO.
    Campos inválidos ou limite: lança ErroNegocio.
    """
    dados, erros = validar_autocadastro(
        formulario.get("nome"), formulario.get("email"),
        formulario.get("senha"), formulario.get("confirmacao"))
    if erros:
        raise ErroNegocio(MSG_CORRIJA, erros)

    email = dados["email"]
    # O hash é gerado sempre, mesmo se o e-mail já existir: ele é a parte
    # demorada, e assim os dois casos levam o mesmo tempo para responder
    # (pelo tempo também daria para descobrir quais e-mails existem).
    senha_hash = gerar_hash_senha(dados["senha"])
    barrado = False

    try:
        with transacao() as sessao:
            if passou_do_limite(sessao, ip):
                # Não conta como novo pedido: tem ação própria, como o login_bloqueado
                registrar_log(sessao, "seguranca", "cadastro_limite", nivel="aviso",
                              email_tentado=email, ip=ip,
                              detalhes=f"mais de {MAX_CADASTROS_POR_IP} pedidos de cadastro "
                                       f"deste IP em 1 hora")
                barrado = True

            elif sessao.query(Usuario.id).filter(Usuario.email == email).first():
                registrar_log(sessao, "seguranca", "cadastro_solicitado", nivel="aviso",
                              email_tentado=email, ip=ip,
                              detalhes="e-mail já cadastrado: nada foi criado")

            else:
                novo = Usuario(nome=dados["nome"], email=email, senha_hash=senha_hash,
                               perfil_id=None, ativo=True)  # sem perfil = aguardando aprovação
                sessao.add(novo)
                sessao.flush()  # INSERT agora, para ter o id no log
                # O usuário e o log vão juntos no mesmo commit (RN22, RN53)
                registrar_log(sessao, "seguranca", "cadastro_solicitado", usuario_id=novo.id,
                              email_tentado=email, entidade="usuarios", entidade_id=novo.id,
                              detalhes="aguardando aprovação", ip=ip)
    except IntegrityError:
        # Caso raro: dois envios do mesmo e-mail ao mesmo tempo. O outro já
        # criou o usuário; a resposta continua a mesma.
        pass

    # Lançado FORA do "with" para o log da tentativa barrada ser gravado
    # (dentro, o transacao() faria rollback), igual ao auth_service.
    if barrado:
        raise ErroNegocio(MSG_LIMITE)
