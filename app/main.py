"""
Ponto de entrada da aplicação Hibrix.

Para rodar (na pasta raiz do projeto):  uvicorn app.main:app --reload
"""
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.routes import paginas

app = FastAPI(title="Hibrix", description="Gestão de estoque híbrido")

# Arquivos estáticos (CSS, JS, imagens) ficam acessíveis em /static/...
app.mount("/static", StaticFiles(directory="static"), name="static")

# Cada grupo de rotas fica em um arquivo dentro de app/routes/
app.include_router(paginas.router)
