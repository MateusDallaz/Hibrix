"""
Rotas gerais: página inicial e verificação de saúde da aplicação.
"""
from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

from app.database import banco_disponivel

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/")
def pagina_inicial(request: Request):
    """Mostra a página inicial (templates/index.html)."""
    return templates.TemplateResponse(request, "index.html", {"titulo": "Início"})


@router.get("/saude")
def saude():
    """
    Indica se a aplicação está no ar e se o banco responde.
    Útil para testar a publicação na AlwaysData.
    """
    return {"aplicacao": "ok", "banco": "ok" if banco_disponivel() else "indisponivel"}
