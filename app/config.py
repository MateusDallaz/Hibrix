"""
Configurações do Hibrix.

Todos os dados sensíveis (senha do banco, chaves) vêm do arquivo .env,
nunca do código. Assim o código pode ir para o GitHub sem expor credenciais (RN41).
"""
import os

from dotenv import load_dotenv

# Lê o arquivo .env (se existir) e coloca os valores nas variáveis de ambiente
load_dotenv()

# Versão do sistema. Vai no endereço do CSS, do JS e do favicon
# (style.css?v=1.2.5, no templates/base.html). Os navegadores guardam esses
# arquivos em cache: com um endereço novo, eles baixam a versão nova sem precisar
# de Ctrl+F5. A cada versão nova, atualize VERSAO para os navegadores baixarem os
# arquivos novos. Fica no código (e não no .env) porque muda junto com o código.
VERSAO = "1.2.5"

# Banco de dados (no servidor do curso o banco se chama dallazem_hibrix)
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "dallazem_hibrix")

# Segurança
SECRET_KEY = os.getenv("SECRET_KEY", "")
PBKDF2_ITERACOES = int(os.getenv("PBKDF2_ITERACOES", "210000"))
# True = o cookie de sessão só trafega por HTTPS. Na AlwaysData use true;
# no computador local (http://127.0.0.1) use false, senão o login não funciona.
COOKIE_SEGURO = os.getenv("COOKIE_SEGURO", "false").lower() == "true"

# Mercado Livre (RF06)
ML_CLIENT_ID = os.getenv("ML_CLIENT_ID", "")
ML_CLIENT_SECRET = os.getenv("ML_CLIENT_SECRET", "")
ML_REDIRECT_URI = os.getenv("ML_REDIRECT_URI", "")
