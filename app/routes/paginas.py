"""
Rotas gerais: página inicial, verificação de saúde e as telas iniciais.

A tela /estoque ainda está "em construção": por enquanto ela só serve para
mostrar a proteção de login e permissão (RN24) funcionando. O conteúdo
(T04) vem numa próxima etapa. A T02 /envios fica em routes/envios.py.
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


@router.get("/estoque")
def estoque(request: Request, usuario: Usuario = Depends(exigir_permissao("ver_estoque"))):
    return templates.TemplateResponse(
        request, "em_construcao.html", {"titulo": "Estoque", "usuario": usuario})
