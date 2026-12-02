"""
Configuração única do Jinja2 (páginas HTML), usada por todas as rotas.
Fica num arquivo próprio para não criar um objeto diferente em cada rota.

Além dos templates, deixa algumas funções disponíveis em TODAS as páginas:
- itens_do_menu(usuario): menu lateral filtrado pelas permissões (app/menu.py)
- tem_permissao(usuario, "codigo"): para esconder botões que o perfil não pode usar
- nivel_abaixo(usuario, nivel): para mostrar Editar/Inativar só onde a RN43 deixa
- pegar_mensagens(request): mensagens de retorno (app/mensagens.py)
- filtro "rotulo": código do banco → texto de tela (app/rotulos.py)
- VERSAO: versão do sistema, usada no ?v= do CSS, do JS e do favicon (contra o cache)
"""
from fastapi.templating import Jinja2Templates

from app.config import VERSAO
from app.dependencias import nivel_abaixo, tem_permissao
from app.mensagens import pegar_mensagens
from app.menu import itens_do_menu
from app.rotulos import moeda, rotulo
from app.services.venda_service import pode_cancelar, proximo_status

templates = Jinja2Templates(directory="templates")

# Versão do sistema (app/config.py): vai no ?v= dos arquivos estáticos, contra o cache
templates.env.globals["VERSAO"] = VERSAO
templates.env.globals["itens_do_menu"] = itens_do_menu
templates.env.globals["tem_permissao"] = tem_permissao
templates.env.globals["nivel_abaixo"] = nivel_abaixo  # RN43: mostrar ações só onde pode
templates.env.globals["pegar_mensagens"] = pegar_mensagens
templates.env.filters["rotulo"] = rotulo
templates.env.filters["moeda"] = moeda  # {{ valor | moeda }} → R$ 1.234,56
# RN13/RN14: qual botão de status mostrar em cada venda (o backend confere de novo)
templates.env.globals["proximo_status"] = proximo_status
templates.env.globals["pode_cancelar"] = pode_cancelar
