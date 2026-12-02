"""
Rotas da T02 Envios de amanhã (RF10, RN12, RN34, RN35).

- GET  /envios?data=AAAA-MM-DD → a lista do dia de coleta (padrão: próximo dia útil)
- POST /envios/reservar        → reserva as peças para a coleta escolhida
- POST /envios/avancar-em-massa → avança as vendas marcadas para a próxima etapa (RF11)
- POST /envios/baixa-loja/{id}  → marca que a venda cancelada teve baixa no sistema da loja (RF22)

A data pode ser trocada na tela para o caso de feriado municipal, que a
biblioteca holidays não conhece (RN12).
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.datas import hoje
from app.dependencias import exigir_permissao, ip_do_cliente, tem_permissao
from app.jinja import templates
from app.mensagens import adicionar_mensagem
from app.models import Usuario
from app.services import venda_service
from app.services.coleta_service import proximo_dia_coleta
from app.services.erros import ErroNegocio, RegistroNaoEncontrado
from app.validations.vendas import converter_data, validar_selecao_em_massa

router = APIRouter(prefix="/envios")


def dia_da_coleta(texto):
    """
    Lê a data da tela. Vazia, inválida ou que não esteja no futuro → próximo
    dia de coleta. Devolve (data, aviso ou None).
    """
    if not texto:
        return proximo_dia_coleta(), None
    dia = converter_data(texto)
    if dia is None or dia <= hoje():
        return proximo_dia_coleta(), "Data inválida: a coleta precisa ser uma data futura."
    return dia, None


@router.get("")
def envios(request: Request, data: str = "", usuario: Usuario = Depends(exigir_permissao("ver_envios"))):
    dia, aviso = dia_da_coleta(data)
    # RN38: o bloco "Próximos dias" só para quem tem "ver previsões"
    com_previsao = tem_permissao(usuario, "ver_previsoes")
    # O mesmo "hoje" separa as seções Hoje/Amanhã e marca as atrasadas
    dia_de_hoje = hoje()
    lista = venda_service.lista_de_envios(dia, com_previsao, dia_de_hoje)
    return templates.TemplateResponse(
        request, "envios.html",
        {
            "titulo": "Envios de amanhã",
            "usuario": usuario,
            "dia": dia,
            "hoje": dia_de_hoje,
            "eh_padrao": dia == proximo_dia_coleta(),
            "aviso": aviso,
            "com_previsao": com_previsao,
            # Seção "Canceladas: dar baixa no sistema da loja" (RF22); todos que veem
            # os envios veem a lista, o botão só aparece com alterar_status_venda
            "canceladas": venda_service.canceladas_aguardando_baixa(),
            "dias_para_baixa": venda_service.DIAS_PARA_BAIXA,
            **lista,
        },
    )


@router.post("/reservar")
async def reservar(request: Request, usuario: Usuario = Depends(exigir_permissao("sincronizar_vendas"))):
    """
    Reserva para a coleta (J1, passo 3). Usa a permissão de sincronizar vendas,
    porque no fluxo normal a reserva acontece logo depois da sincronização.
    """
    formulario = await request.form()
    dia, aviso = dia_da_coleta(formulario.get("data", ""))
    if aviso:
        adicionar_mensagem(request, aviso, "erro")
        return RedirectResponse("/envios", status_code=303)

    resumo = venda_service.reservar_para_coleta(dia, usuario, ip_do_cliente(request))
    if any(resumo.values()):
        texto = f"Reservas feitas: {resumo['interno']} interno, {resumo['drop']} drop"
        if resumo["sem_cadastro"]:
            texto += f" ({resumo['sem_cadastro']} com SKU sem cadastro)"
        adicionar_mensagem(request, texto + ".")
    else:
        adicionar_mensagem(request, "Nenhuma venda aguardando reserva para esta coleta.", "aviso")
    return RedirectResponse(f"/envios?data={dia.isoformat()}", status_code=303)


@router.post("/avancar-em-massa")
async def avancar_em_massa(request: Request,
                           usuario: Usuario = Depends(exigir_permissao("alterar_status_venda"))):
    """
    Edição em massa (RF11): cada venda marcada avança só para o PRÓXIMO status
    dela (RN13), pela mesma regra do botão de cada linha. Cancelar continua só
    individual. Resultado parcial: o que pode avançar avança, o resto é listado.
    Sem a permissão alterar_status_venda: 403 + log (RN24), pelo exigir_permissao.
    """
    formulario = await request.form()
    # Volta para o mesmo dia da tela (POST → redirect → GET)
    dia, aviso_data = dia_da_coleta(formulario.get("data", ""))
    destino = f"/envios?data={dia.isoformat()}" if not aviso_data else "/envios"

    itens, erro = validar_selecao_em_massa(formulario.getlist("vendas"))
    if erro:
        adicionar_mensagem(request, erro, "erro")
        return RedirectResponse(destino, status_code=303)

    avancadas, falhas = venda_service.avancar_em_massa(itens, usuario, ip_do_cliente(request))
    if avancadas:
        adicionar_mensagem(request, f"{len(avancadas)} venda(s) avançada(s) para a próxima etapa.")
    if falhas:
        adicionar_mensagem(request, f"{len(falhas)} não avançaram: " + "; ".join(falhas) + ".",
                           "aviso" if avancadas else "erro")
    return RedirectResponse(destino, status_code=303)


@router.post("/baixa-loja/{venda_id}")
async def baixa_loja(venda_id: int, request: Request,
                     usuario: Usuario = Depends(exigir_permissao("alterar_status_venda"))):
    """
    Botão "Baixa feita" da seção Canceladas (RF22, RN57): marca que a venda
    cancelada já teve baixa no sistema da loja (2ERP). Não muda status nem peças.
    Sem a permissão alterar_status_venda: 403 + log (RN24), pelo exigir_permissao.
    """
    formulario = await request.form()
    # Volta para o mesmo dia da tela (POST → redirect → GET)
    dia, aviso_data = dia_da_coleta(formulario.get("data", ""))
    destino = f"/envios?data={dia.isoformat()}" if not aviso_data else "/envios"
    try:
        venda, gravou = venda_service.registrar_baixa_loja(venda_id, usuario, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
    else:
        if gravou:
            adicionar_mensagem(request, f"Baixa registrada: pedido {venda.pedido_ml}.")
        else:  # outra pessoa já tinha dado baixa: não é erro
            adicionar_mensagem(request, f"O pedido {venda.pedido_ml} já estava com a baixa registrada "
                                        f"em {venda.baixa_loja_em:%d/%m/%Y %H:%M}.", "aviso")
    return RedirectResponse(destino + "#canceladas", status_code=303)
