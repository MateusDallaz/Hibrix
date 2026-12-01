"""
Rotas de entrada e saída do sistema (RF01, RN47, RN49).

- GET  /login  → mostra o formulário
- POST /login  → confere e-mail e senha e abre a sessão
- POST /logout → fecha a sessão
- GET  /cadastro → formulário público de autocadastro
- POST /cadastro → cria o usuário sem perfil, aguardando aprovação
"""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from app.database import transacao
from app.dependencias import ip_do_cliente, usuario_logado
from app.jinja import templates
from app.mensagens import adicionar_mensagem
from app.models import Usuario
from app.services import cadastro_service
from app.services.auth_service import ErroLogin, autenticar
from app.services.erros import ErroNegocio
from app.services.log_service import registrar_log
from app.telas import url_da_tela

router = APIRouter()


def mostrar_login(request, erro=None, email="", status_code=200):
    return templates.TemplateResponse(
        request, "login.html",
        {"titulo": "Entrar", "erro": erro, "email": email},
        status_code=status_code,
    )


@router.get("/login")
def pagina_login(request: Request):
    return mostrar_login(request)


@router.post("/login")
def fazer_login(request: Request, email: str = Form(""), senha: str = Form("")):
    # Validação no backend (o "required" do HTML pode ser burlado)
    if not email.strip() or not senha:
        return mostrar_login(request, "Preencha o e-mail e a senha.", email, 400)

    try:
        usuario = autenticar(email, senha, ip_do_cliente(request))
    except ErroLogin as erro:
        return mostrar_login(request, str(erro), email, 401)

    # Limpa qualquer sessão anterior antes de gravar a nova (evita que alguém
    # "plante" uma sessão no navegador de outra pessoa e aproveite depois do login)
    request.session.clear()
    request.session["usuario_id"] = usuario.id

    destino = url_da_tela(usuario.perfil.tela_inicial)  # RN47 (app/telas.py)
    # 303 faz o navegador abrir o destino com GET (não reenvia o formulário)
    return RedirectResponse(destino, status_code=303)


@router.post("/logout")
def sair(request: Request, usuario: Usuario = Depends(usuario_logado)):
    with transacao() as sessao:
        registrar_log(sessao, "acesso", "logout", usuario_id=usuario.id,
                      email_tentado=usuario.email, ip=ip_do_cliente(request))
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


# ===========================================================================
# AUTOCADASTRO (cadastro_service): rotas públicas, sem login
# ===========================================================================
def mostrar_cadastro(request, form=None, erros=None, erro_geral=None, status_code=200):
    return templates.TemplateResponse(
        request, "cadastro.html",
        {"titulo": "Solicitar cadastro", "form": form or {}, "erros": erros or {},
         "erro_geral": erro_geral},
        status_code=status_code,
    )


@router.get("/cadastro")
def pagina_cadastro(request: Request):
    return mostrar_cadastro(request)


@router.post("/cadastro")
async def enviar_cadastro(request: Request):
    form = dict(await request.form())
    try:
        cadastro_service.solicitar_cadastro(form, ip_do_cliente(request))
    except ErroNegocio as erro:
        # A senha e a confirmação nunca voltam para a página
        form.pop("senha", None)
        form.pop("confirmacao", None)
        # 429 = muitas requisições (limite por IP); 500 = erro do sistema; 400 = campo inválido
        if erro.mensagem == cadastro_service.MSG_LIMITE:
            status = 429
        elif erro.mensagem == cadastro_service.MSG_FALHA:
            status = 500
        else:
            status = 400
        return mostrar_cadastro(request, form, erro.erros, erro.mensagem, status)

    # Mesma resposta para cadastro novo e e-mail repetido (cadastro_service)
    adicionar_mensagem(request, cadastro_service.MSG_ENVIADO)
    return RedirectResponse("/login", status_code=303)
