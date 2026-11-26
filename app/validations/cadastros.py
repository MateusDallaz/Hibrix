"""
Validações dos cadastros de fornecedores e produtos (T06, seção 10 do planejamento).

Cada função validar_...() recebe o que veio do formulário (sempre texto) e
devolve dois dicionários:
    dados: os valores já limpos e convertidos, prontos para gravar
    erros: {campo: mensagem} — vazio quando está tudo certo

Aqui ficam só as regras que dá para conferir olhando o próprio dado
(vazio, tamanho, formato). Regras que precisam consultar o banco, como
código repetido (RN01, RN03), ficam nos services.
"""
import re
from decimal import Decimal, InvalidOperation

from app.models import MODELOS_PRODUTO

TAMANHO_MAX_CODIGO = 30          # colunas codigo_interno e codigo_fabricante
CUSTO_MAXIMO = Decimal("99999999.99")  # maior valor que cabe em Numeric(10, 2)


def limpar_texto(valor):
    """Tira os espaços das pontas. None vira texto vazio."""
    return (valor or "").strip()


def normalizar_codigo(codigo):
    """
    RN02: maiúsculas, sem espaços e sem hífen. "FT - 4042" → "FT4042".
    Os zeros à esquerda ficam ("000752" continua "000752") porque o código
    é tratado sempre como texto, nunca como número.
    Além do hífen comum, remove os traços "–" e "—", que o Excel às vezes
    coloca no lugar do hífen sem a pessoa perceber.
    """
    return re.sub(r"[\s\-–—]", "", limpar_texto(codigo).upper())


def validar_codigo(codigo, nome_do_campo):
    """Normaliza e confere o tamanho (1 a 30). Devolve (codigo, erro ou None)."""
    codigo = normalizar_codigo(codigo)
    if not codigo:
        return codigo, f"Informe o {nome_do_campo}."
    if len(codigo) > TAMANHO_MAX_CODIGO:
        return codigo, f"O {nome_do_campo} pode ter no máximo {TAMANHO_MAX_CODIGO} caracteres."
    return codigo, None


def converter_custo(texto):
    """
    RN05: número maior que zero, com até 2 casas decimais.
    Aceita "150.50" (campo numérico do navegador) e "150,50" (jeito
    brasileiro). Se tiver vírgula, o ponto é tratado como separador de
    milhar: "1.234,56" → 1234.56.
    Devolve (Decimal, erro ou None).
    """
    texto = limpar_texto(texto)
    if not texto:
        return None, "Informe o custo."
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        valor = Decimal(texto)
    except InvalidOperation:
        return None, "O custo precisa ser um número."
    if not valor.is_finite():  # Decimal aceita "NaN" e "Infinity"; aqui não
        return None, "O custo precisa ser um número."
    if valor <= 0:
        return None, "O custo deve ser maior que zero."
    if valor.as_tuple().exponent < -2:
        return None, "O custo pode ter no máximo 2 casas decimais."
    if valor > CUSTO_MAXIMO:
        return None, "Custo acima do limite permitido."
    return valor, None


def converter_id(texto):
    """Texto do <select> → número inteiro, ou None se vazio/inválido."""
    try:
        return int(limpar_texto(texto))
    except ValueError:
        return None


def validar_fornecedor(nome, contato):
    erros = {}
    nome = limpar_texto(nome)
    contato = limpar_texto(contato)

    if not nome:
        erros["nome"] = "Informe o nome do fornecedor."
    elif len(nome) > 100:
        erros["nome"] = "O nome pode ter no máximo 100 caracteres."
    if len(contato) > 150:
        erros["contato"] = "O contato pode ter no máximo 150 caracteres."

    return {"nome": nome, "contato": contato or None}, erros


def validar_produto(codigo_interno, codigo_fabricante, nome, fornecedor_id,
                    modelo, custo_padrao, sob_encomenda):
    erros = {}

    codigo_interno, erro = validar_codigo(codigo_interno, "código interno")
    if erro:
        erros["codigo_interno"] = erro

    codigo_fabricante, erro = validar_codigo(codigo_fabricante, "código do fabricante")
    if erro:
        erros["codigo_fabricante"] = erro

    nome = limpar_texto(nome)
    if not nome:
        erros["nome"] = "Informe o nome do produto."
    elif len(nome) > 150:
        erros["nome"] = "O nome pode ter no máximo 150 caracteres."

    fornecedor_id = converter_id(fornecedor_id)
    if fornecedor_id is None:
        erros["fornecedor_id"] = "Escolha o fornecedor."

    modelo = limpar_texto(modelo)
    if modelo and modelo not in MODELOS_PRODUTO:
        erros["modelo"] = "Modelo inválido."

    custo_padrao, erro = converter_custo(custo_padrao)
    if erro:
        erros["custo_padrao"] = erro

    dados = {
        "codigo_interno": codigo_interno,
        "codigo_fabricante": codigo_fabricante,
        "nome": nome,
        "fornecedor_id": fornecedor_id,
        "modelo": modelo or None,   # vazio = produto sem modelo
        "custo_padrao": custo_padrao,
        "sob_encomenda": bool(sob_encomenda),  # checkbox marcado envia "on"
    }
    return dados, erros


def sugere_sob_encomenda(*codigos):
    """
    RN39: código terminado em X (engate de inox Brucke) costuma ser sob
    encomenda. É só uma sugestão: quem decide é o usuário no cadastro.
    """
    return any(codigo.endswith("X") for codigo in codigos if codigo)
