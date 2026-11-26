"""
Itens do menu lateral.

Cada item só aparece para quem tem a permissão dele (RN24). Esconder o item
é só para a tela ficar limpa: a proteção de verdade continua sendo o
exigir_permissao() na rota, porque qualquer um pode digitar o endereço.

Para colocar uma tela nova no menu, basta acrescentar uma linha em MENU.
A ordem da lista é a ordem que aparece na tela.
"""
from app.dependencias import tem_permissao

MENU = [
    # (área, título, endereço, permissão necessária)
    ("Envios", "Envios de amanhã", "/envios", "ver_envios"),
    ("Estoque", "Estoque", "/estoque", "ver_estoque"),
    ("Cadastros", "Produtos", "/cadastros/produtos", "gerenciar_produtos"),
    ("Cadastros", "Fornecedores", "/cadastros/fornecedores", "gerenciar_fornecedores"),
    ("Administração", "Usuários", "/administracao/usuarios", "gerenciar_usuarios"),
    ("Administração", "Perfis", "/administracao/perfis", "gerenciar_perfis"),
]


def itens_do_menu(usuario):
    """
    Devolve só os itens que o usuário pode ver, agrupados por área:
        [("Envios", [{"titulo": ..., "url": ...}]), ("Estoque", [...])]
    """
    areas = {}  # o dicionário guarda a ordem em que as áreas aparecem
    for area, titulo, url, permissao in MENU:
        if tem_permissao(usuario, permissao):
            areas.setdefault(area, []).append({"titulo": titulo, "url": url})
    return list(areas.items())
