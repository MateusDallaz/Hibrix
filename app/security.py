"""
Hash e verificação de senhas com PBKDF2 + SHA-512 (RN40).

Por que não guardar só o SHA-512 da senha?
- Sem salt, duas pessoas com a mesma senha teriam o mesmo hash, e tabelas
  prontas de hashes (rainbow tables) descobririam senhas comuns.
- Sem iterações, um computador testa bilhões de senhas por segundo.

O PBKDF2 aplica o SHA-512 milhares de vezes (iterações) junto com um salt
aleatório e diferente para cada usuário.

Formato guardado no banco (uma única coluna de texto, usuarios.senha_hash):
    pbkdf2_sha512$<iteracoes>$<salt em hex>$<hash em hex>
Guardar as iterações junto permite aumentar o número no futuro sem
invalidar as senhas antigas.
"""
import hashlib
import hmac
import secrets

from app import config

ALGORITMO = "pbkdf2_sha512"


def gerar_hash_senha(senha: str) -> str:
    """Recebe a senha em texto e devolve o texto que vai para o banco."""
    salt = secrets.token_bytes(16)
    iteracoes = config.PBKDF2_ITERACOES
    hash_bytes = hashlib.pbkdf2_hmac("sha512", senha.encode("utf-8"), salt, iteracoes)
    return f"{ALGORITMO}${iteracoes}${salt.hex()}${hash_bytes.hex()}"


def verificar_senha(senha: str, hash_salvo: str) -> bool:
    """Confere se a senha digitada corresponde ao hash salvo no banco."""
    try:
        algoritmo, iteracoes, salt_hex, hash_hex = hash_salvo.split("$")
    except ValueError:
        return False
    if algoritmo != ALGORITMO:
        return False

    hash_calculado = hashlib.pbkdf2_hmac(
        "sha512", senha.encode("utf-8"), bytes.fromhex(salt_hex), int(iteracoes)
    )
    # compare_digest compara em tempo constante (evita ataque de temporização)
    return hmac.compare_digest(hash_calculado.hex(), hash_hex)
