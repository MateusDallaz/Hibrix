"""
Ponto de entrada da aplicação Hibrix.

Para rodar (na pasta raiz do projeto):  uvicorn app.main:app --reload
"""
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from app import config
from app.jinja import templates
from app.routes import administracao, auth, cadastros, envios, estoque, paginas, vendas

# Sem SECRET_KEY qualquer pessoa conseguiria forjar o cookie de sessão.
# Melhor a aplicação nem subir do que subir insegura.
if not config.SECRET_KEY:
    raise RuntimeError("Defina SECRET_KEY no arquivo .env antes de iniciar o Hibrix.")

app = FastAPI(title="Hibrix", description="Gestão de estoque híbrido", version=config.VERSAO)

# Sessão de login guardada num cookie assinado com a SECRET_KEY
app.add_middleware(
    SessionMiddleware,
    secret_key=config.SECRET_KEY,
    session_cookie="hibrix_sessao",
    max_age=8 * 60 * 60,              # 8 horas (um dia de trabalho)
    same_site="lax",                  # não envia o cookie em formulários vindos de outros sites
    https_only=config.COOKIE_SEGURO,  # na AlwaysData (HTTPS) deve ser True
)

# Arquivos estáticos (CSS, JS, imagens) ficam acessíveis em /static/...
app.mount("/static", StaticFiles(directory="static"), name="static")

# Cada grupo de rotas fica em um arquivo dentro de app/routes/
app.include_router(paginas.router)
app.include_router(auth.router)
app.include_router(cadastros.router)
app.include_router(administracao.router)
app.include_router(envios.router)
app.include_router(vendas.router)
app.include_router(estoque.router)

MENSAGENS_ERRO = {
    404: "Página não encontrada.",
    405: "Operação não permitida.",
}


@app.exception_handler(StarletteHTTPException)
async def tratar_erro_http(request: Request, erro: StarletteHTTPException):
    """
    Mostra os erros como página do Hibrix em vez de JSON.
    401 (não logado) manda direto para o login.
    """
    if erro.status_code == 401:
        return RedirectResponse("/login", status_code=303)

    mensagem = MENSAGENS_ERRO.get(erro.status_code, erro.detail)
    return templates.TemplateResponse(
        request, "erro.html",
        {"titulo": "Erro", "codigo": erro.status_code, "mensagem": mensagem},
        status_code=erro.status_code,
    )
