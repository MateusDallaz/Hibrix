"""
Conexão com o banco MySQL/MariaDB usando SQLAlchemy.

- engine: o "motor" que sabe falar com o MySQL. Usa o PyMySQL por baixo
  (por isso a URL começa com mysql+pymysql://).
- SessionLocal: fábrica de sessões. Cada sessão é uma conversa com o banco,
  onde as alterações ficam pendentes até o commit.
- Base: classe-mãe de todas as tabelas (models.py).
- transacao(): usado com "with". Se tudo der certo, confirma (commit);
  se acontecer qualquer erro, desfaz tudo (rollback). Isso atende à regra
  básica 10 e às RN22 e RN53 (a ação e o log vão juntos ou não vão).

Exemplo de uso:

    with transacao() as sessao:
        sessao.add(Peca(produto_id=1, custo=150))
        sessao.add(Log(tipo="auditoria", acao="peca_criada"))
    # se o segundo add falhar no commit, o primeiro também é desfeito
"""
from contextlib import contextmanager
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app import config

# quote_plus protege senhas com caracteres especiais (@, #, /) dentro da URL
URL_BANCO = (
    f"mysql+pymysql://{config.DB_USER}:{quote_plus(config.DB_PASSWORD)}"
    f"@{config.DB_HOST}:{config.DB_PORT}/{config.DB_NAME}?charset=utf8mb4"
)

# pool_pre_ping testa a conexão antes de usar: evita erro quando o MySQL
# da AlwaysData fecha conexões paradas há muito tempo.
engine = create_engine(URL_BANCO, pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

Base = declarative_base()


@contextmanager
def transacao():
    """Abre uma sessão, faz commit no fim ou rollback se der erro."""
    sessao = SessionLocal()
    try:
        yield sessao
        sessao.commit()
    except Exception:
        sessao.rollback()
        raise
    finally:
        sessao.close()


def banco_disponivel() -> bool:
    """Testa se o banco está respondendo (usado na rota /saude)."""
    try:
        with transacao() as sessao:
            sessao.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
