"""
Rotas da T03 Vendas e das ações de status (RF08, RF11, RN13, RN14).

- GET  /vendas                     → lista com filtros + formulário de venda manual
- POST /vendas/manual              → cadastra a venda e já cruza com o estoque
- POST /vendas/{id}/status         → avança uma etapa (Separada, Pedida, Enviada)
- POST /vendas/{id}/cancelar       → cancela e libera as peças
- POST /vendas/importar            → importa a planilha de vendas do ML (RF07)

O histórico de importações (RF15) aparece no fim da página.
A sincronização pela API (RF06) entra nesta mesma tela numa próxima etapa.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.dependencias import exigir_alguma_permissao, exigir_permissao, ip_do_cliente, tem_permissao
from app.jinja import templates
from app.mensagens import adicionar_mensagem
from app.models import ORIGENS_ENVIO, STATUS_VENDA, Usuario
from app.services import importacao_service, venda_service
from app.services.erros import ErroNegocio, RegistroNaoEncontrado
from app.services.planilha_vendas_ml import AVISO_DADOS_INCOMPLETOS
from app.validations.cadastros import converter_id
from app.validations.vendas import converter_data

router = APIRouter(prefix="/vendas")

pode_abrir_vendas = exigir_alguma_permissao(
    "sincronizar_vendas", "cadastrar_venda_manual", "alterar_status_venda")
pode_cadastrar = exigir_permissao("cadastrar_venda_manual")
pode_mudar_status = exigir_permissao("alterar_status_venda")
pode_importar = exigir_permissao("sincronizar_vendas")


def destino_seguro(url):
    """
    Para onde voltar depois da ação (a T02 ou a T03). Só aceita endereço
    interno ("/envios..."); "//site.com" ou "/\\site.com" levariam a outro
    site (redirecionamento aberto).
    """
    if url and url.startswith("/") and not url.startswith(("//", "/\\")):
        return url
    return "/vendas"


def pagina_vendas(request, usuario, form=None, erros=None, erro_geral=None, status_code=200,
                  form_importacao=None, erros_importacao=None):
    filtros = {
        "status": request.query_params.get("status", ""),
        "origem": request.query_params.get("origem", ""),
        "data_de": request.query_params.get("data_de", ""),
        "data_ate": request.query_params.get("data_ate", ""),
    }
    # Filtro com valor fora da lista é ignorado (não quebra a consulta)
    status = filtros["status"] if filtros["status"] in STATUS_VENDA else ""
    origem = filtros["origem"] if filtros["origem"] in ORIGENS_ENVIO else ""
    vendas = venda_service.listar_vendas(status, origem, converter_data(filtros["data_de"]),
                                         converter_data(filtros["data_ate"]))
    return templates.TemplateResponse(
        request, "vendas.html",
        {
            "titulo": "Vendas",
            "usuario": usuario,
            "vendas": vendas,
            "contas": venda_service.listar_contas_ativas(),
            "filtros": filtros,
            "lista_status": [s for s in STATUS_VENDA if s != "concluida"],  # concluída é só balcão
            "lista_origens": ORIGENS_ENVIO,
            "form": form or {"quantidade": "1"},
            "erros": erros or {},
            "erro_geral": erro_geral,
            # RF15: o histórico só aparece para quem pode importar/sincronizar
            "importacoes": (importacao_service.listar_importacoes()
                            if tem_permissao(usuario, "sincronizar_vendas") else []),
            "form_importacao": form_importacao or {},
            "erros_importacao": erros_importacao or {},
        },
        status_code=status_code,
    )


@router.get("")
def vendas(request: Request, usuario: Usuario = Depends(pode_abrir_vendas)):
    return pagina_vendas(request, usuario)


@router.post("/manual")
async def venda_manual(request: Request, usuario: Usuario = Depends(pode_cadastrar)):
    form = dict(await request.form())
    try:
        venda, resumo = venda_service.registrar_venda_manual(form, usuario, ip_do_cliente(request))
    except ErroNegocio as erro:
        return pagina_vendas(request, usuario, form, erro.erros, erro.mensagem, 400)

    texto = f"Venda {venda.pedido_ml} cadastrada."
    if venda.produto_id is None:
        adicionar_mensagem(request, texto + " SKU sem cadastro: o envio será por drop (RN07).", "aviso")
    elif venda.origem_envio == "interno":
        adicionar_mensagem(request, texto + " Peça reservada: envio interno.")
    elif venda.origem_envio == "drop":
        adicionar_mensagem(request, texto + " Sem peças suficientes: envio por drop.")
    else:
        adicionar_mensagem(request, texto + " A origem do envio será definida na véspera da coleta.")
    return RedirectResponse("/vendas", status_code=303)


@router.post("/importar")
async def importar(request: Request, usuario: Usuario = Depends(pode_importar)):
    """RF07: recebe o arquivo, importa e mostra o resumo (o detalhe fica no histórico)."""
    form = await request.form()
    arquivo = form.get("arquivo")
    conteudo = await arquivo.read() if hasattr(arquivo, "read") else b""
    nome = getattr(arquivo, "filename", "") or ""
    try:
        resumo = importacao_service.importar_planilha(
            conteudo, nome, converter_id(form.get("conta_ml_id")), usuario, ip_do_cliente(request))
    except ErroNegocio as erro:
        return pagina_vendas(request, usuario, erro_geral=erro.mensagem, status_code=400,
                             form_importacao={"conta_ml_id": form.get("conta_ml_id")},
                             erros_importacao=erro.erros)

    texto = (f"Planilha importada: {resumo['importadas']} venda(s) nova(s), "
             f"{resumo['canceladas']} cancelada(s), {resumo['ignoradas']} linha(s) ignorada(s). "
             f"Reserva: {resumo['interno']} interno, {resumo['drop']} drop")
    if resumo["sem_cadastro"]:
        texto += f" ({resumo['sem_cadastro']} com SKU sem cadastro)"
    texto += ". Veja o relatório no histórico de importações."
    adicionar_mensagem(request, texto, "aviso" if resumo["ignoradas"] else "sucesso")
    if resumo["aviso_ml"]:
        # Alerta separado e destacado: o relatório do ML veio com dados faltando
        adicionar_mensagem(request, AVISO_DADOS_INCOMPLETOS, "aviso")
    return RedirectResponse("/vendas#importacoes", status_code=303)


@router.post("/{venda_id}/status")
async def mudar_status(venda_id: int, request: Request, usuario: Usuario = Depends(pode_mudar_status)):
    form = await request.form()
    try:
        venda = venda_service.avancar_status(venda_id, form.get("novo_status", ""), usuario,
                                             ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
    else:
        adicionar_mensagem(request, f"Pedido {venda.pedido_ml} atualizado.")
    return RedirectResponse(destino_seguro(form.get("voltar")), status_code=303)


@router.post("/{venda_id}/cancelar")
async def cancelar(venda_id: int, request: Request, usuario: Usuario = Depends(pode_mudar_status)):
    form = await request.form()
    try:
        venda = venda_service.cancelar_venda(venda_id, usuario, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
    else:
        adicionar_mensagem(request, f"Pedido {venda.pedido_ml} cancelado. As peças reservadas voltaram ao estoque.")
    return RedirectResponse(destino_seguro(form.get("voltar")), status_code=303)
