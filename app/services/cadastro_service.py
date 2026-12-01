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
- Erro inesperado do banco ao gravar (qualquer IntegrityError que NÃO seja o
  e-mail duplicado, código 1062): vai para o log de segurança
  ("cadastro_erro") e para o log do servidor, e a pessoa vê uma mensagem de
  erro genérica. Nunca um "sucesso" falso.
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
# Serve para e-mail novo E para e-mail repetido, sem prometer o que não aconteceu
MSG_ENVIADO = ("Pedido recebido. Se este e-mail ainda não tiver cadastro, ele ficará aguardando "
               "a aprovação de um administrador. Se você já tem conta, faça login ou fale com o "
               "administrador.")
MSG_LIMITE = "Não foi possível enviar o cadastro agora. Tente novamente mais tarde."
MSG_FALHA = "Não foi possível registrar o cadastro por um erro no sistema. Avise o administrador."

ERRO_MYSQL_DUPLICADO = 1062  # "Duplicate entry": violou um índice único (aqui, o e-mail)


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


def registrar_falha(email, ip, codigo, erro):
    """
    Guarda o erro inesperado do banco no log de segurança e no log do servidor.
    É uma transação NOVA: a do cadastro já foi desfeita (rollback) pelo erro,
    e nada foi gravado, então aqui só existe o registro da falha.
    Só vai a mensagem do MySQL (ex.: "Column 'perfil_id' cannot be null"),
    nunca os valores enviados: nada de senha nem hash (RN52).
    """
    mensagem = str(erro.orig.args[1])[:300] if len(getattr(erro.orig, "args", ())) > 1 else ""
    print(f"[cadastro] erro {codigo} do banco ao gravar o cadastro de {email}: {mensagem}")
    try:
        with transacao() as sessao:
            registrar_log(sessao, "seguranca", "cadastro_erro", nivel="critico",
                          email_tentado=email, ip=ip,
                          detalhes=f"erro {codigo} do banco; nada foi gravado: {mensagem}")
    except Exception as erro_log:
        # Se nem o log puder ser gravado (banco fora do ar), fica o print acima
        print(f"[cadastro] também não foi possível gravar o log: {erro_log}")


def solicitar_cadastro(formulario, ip):
    """
    Recebe o formulário da tela /cadastro (nome, email, senha, confirmacao).
    Deu certo (ou e-mail repetido): não devolve nada; a rota mostra MSG_ENVIADO.
    Campos inválidos, limite ou erro do banco: lança ErroNegocio.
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
    except IntegrityError as erro:
        # O MySQL manda o código do erro em erro.orig.args[0]
        codigo = erro.orig.args[0] if getattr(erro.orig, "args", None) else None
        if codigo != ERRO_MYSQL_DUPLICADO:
            # Qualquer outro problema (ex.: coluna obrigatória vazia, erro 1048)
            # NÃO pode virar um "sucesso" falso: registra e avisa o usuário.
            registrar_falha(email, ip, codigo, erro)
            raise ErroNegocio(MSG_FALHA)
        # 1062: dois envios do mesmo e-mail ao mesmo tempo. O outro já criou
        # o usuário; a resposta continua a mesma (proteção contra enumeração).

    # Lançado FORA do "with" para o log da tentativa barrada ser gravado
    # (dentro, o transacao() faria rollback), igual ao auth_service.
    if barrado:
        raise ErroNegocio(MSG_LIMITE)
