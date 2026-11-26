"""
Validações de dados de usuário feitas no servidor (regra 4 do CLAUDE.md).

O HTML/JS também pode validar, mas só para dar retorno rápido: quem decide
é sempre o backend, porque o navegador pode ser burlado.
"""
import re

# Formato simples: algo@algo.algo, sem espaços. Não tenta cobrir todos os
# casos raros de e-mail, só barra o que está claramente errado.
FORMATO_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

TAMANHO_MAX_EMAIL = 120  # mesmo tamanho da coluna usuarios.email


def normalizar_email(email: str) -> str:
    """Tira espaços das pontas e deixa minúsculo, para comparar sempre igual."""
    return (email or "").strip().lower()


def email_valido(email: str) -> bool:
    return len(email) <= TAMANHO_MAX_EMAIL and FORMATO_EMAIL.match(email) is not None


def senha_valida(senha: str) -> bool:
    """RN48: mínimo 5 caracteres e pelo menos 1 caractere especial."""
    return len(senha) >= 5 and re.search(r"[^A-Za-z0-9]", senha) is not None
