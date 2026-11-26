"""
Configuração única do Jinja2 (páginas HTML), usada por todas as rotas.
Fica num arquivo próprio para não criar um objeto diferente em cada rota.
"""
from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory="templates")
