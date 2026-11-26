"""
Configuração única do Jinja2 (páginas HTML), usada por todas as rotas.
Fica num arquivo próprio para não criar um objeto diferente em cada rota.

Além dos templates, deixa algumas funções disponíveis em TODAS as páginas:
- itens_do_menu(usuario): menu lateral filtrado pelas permissões (app/menu.py)
- tem_permissao(usuario, "codigo"): para esconder botões que o perfil não pode usar
- pegar_mensagens(request): mensagens de retorno (app/mensagens.py)
- filtro "rotulo": código do banco → texto de tela (app/rotulos.py)
"""
from fastapi.templating import Jinja2Templates

from app.dependencias import tem_permissao
from app.mensagens import pegar_mensagens
from app.menu import itens_do_menu
from app.rotulos import rotulo

templates = Jinja2Templates(directory="templates")

templates.env.globals["itens_do_menu"] = itens_do_menu
templates.env.globals["tem_permissao"] = tem_permissao
templates.env.globals["pegar_mensagens"] = pegar_mensagens
templates.env.filters["rotulo"] = rotulo
