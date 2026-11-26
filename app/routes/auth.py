"""
Rotas de entrada e saída do sistema (RF01, RN47, RN49).

- GET  /login  → mostra o formulário
- POST /login  → confere e-mail e senha e abre a sessão
- POST /logout → fecha a sessão
"""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from app.database import transacao
from app.dependencias import ip_do_cliente, usuario_logado
from app.jinja import templates
from app.models import Usuario
from app.services.auth_service import ErroLogin, autenticar
from app.services.log_service import registrar_log

router = APIRouter()

# RN47: cada perfil tem uma tela inicial. Aqui fica o endereço de cada uma.
TELAS_INICIAIS = {
    "envios": "/envios",
    "estoque": "/estoque",
}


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

    destino = TELAS_INICIAIS.get(usuario.perfil.tela_inicial, "/")
    # 303 faz o navegador abrir o destino com GET (não reenvia o formulário)
    return RedirectResponse(destino, status_code=303)


@router.post("/logout")
def sair(request: Request, usuario: Usuario = Depends(usuario_logado)):
    with transacao() as sessao:
        registrar_log(sessao, "acesso", "logout", usuario_id=usuario.id,
                      email_tentado=usuario.email, ip=ip_do_cliente(request))
    request.session.clear()
    return RedirectResponse("/login", status_code=303)
