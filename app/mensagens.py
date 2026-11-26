"""
Mensagens rápidas de retorno ("Produto salvo.", "Venda cancelada.").

Depois de salvar um formulário a rota redireciona para outra página
(padrão POST → redirecionamento → GET, para o F5 não reenviar o formulário).
Como o redirecionamento perde as variáveis, a mensagem fica guardada na
sessão e é mostrada (e apagada) na próxima página que abrir.

Uso na rota:
    adicionar_mensagem(request, "Produto salvo.")
    return RedirectResponse("/produtos", status_code=303)

A página mostra sozinha, pelo templates/partes/mensagens.html.
"""

TIPOS = ("sucesso", "erro", "aviso")


def adicionar_mensagem(request, texto, tipo="sucesso"):
    if tipo not in TIPOS:
        tipo = "aviso"
    lista = request.session.get("mensagens", [])
    lista.append({"tipo": tipo, "texto": texto})
    request.session["mensagens"] = lista


def pegar_mensagens(request):
    """Devolve as mensagens pendentes e já as apaga da sessão (aparecem uma vez só)."""
    return request.session.pop("mensagens", [])
