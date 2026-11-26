"""
Rotas gerais: página inicial e verificação de saúde.

As telas ficam cada uma no seu arquivo: envios.py (T02), vendas.py (T03),
estoque.py (T04/T05), cadastros.py (T06) e administracao.py (T07).
"""
from fastapi import APIRouter, Request

from app.database import banco_disponivel
from app.jinja import templates

router = APIRouter()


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
