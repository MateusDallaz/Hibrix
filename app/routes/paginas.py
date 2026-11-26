"""
Rotas gerais: página inicial, verificação de saúde e as telas iniciais.

As telas /envios e /estoque ainda estão "em construção": por enquanto elas
só servem para mostrar a proteção de login e permissão (RN24) funcionando.
O conteúdo de cada uma vem nas próximas etapas.
"""
from fastapi import APIRouter, Depends, Request

from app.database import banco_disponivel
from app.dependencias import exigir_permissao
from app.jinja import templates
from app.models import Usuario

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


@router.get("/envios")
def envios(request: Request, usuario: Usuario = Depends(exigir_permissao("ver_envios"))):
    return templates.TemplateResponse(
        request, "em_construcao.html", {"titulo": "Envios de amanhã", "usuario": usuario})


@router.get("/estoque")
def estoque(request: Request, usuario: Usuario = Depends(exigir_permissao("ver_estoque"))):
    return templates.TemplateResponse(
        request, "em_construcao.html", {"titulo": "Estoque", "usuario": usuario})
