"""
Gravação do log de acesso, segurança e auditoria (RF19, RF20, RN50 a RN53).

Regras seguidas aqui:
- RN50: o log é só inserção. Este arquivo só tem a função de INSERIR;
  não existe função para alterar ou apagar log.
- RN52: nunca passe senha, token, Client Secret ou dados de compradores
  nos parâmetros (principalmente em "detalhes").
- RN22/RN53: a função recebe a MESMA sessão da ação. Assim a ação e o log
  vão juntos no commit do transacao(); se um falhar, os dois são desfeitos.

Exemplo:

    with transacao() as sessao:
        venda.status = "cancelada"
        registrar_log(sessao, "auditoria", "venda_cancelada",
                      usuario_id=usuario.id, entidade="vendas", entidade_id=venda.id)
"""
from app.datas import agora
from app.models import Log


def registrar_log(sessao, tipo, acao, nivel="info", usuario_id=None, email_tentado=None,
                  entidade=None, entidade_id=None, detalhes=None, ip=None):
    """
    Adiciona uma linha de log na sessão (o commit é feito pelo transacao()).

    tipo:  "auditoria", "acesso" ou "seguranca"
    nivel: "info", "aviso" ou "critico"
    """
    sessao.add(Log(
        # Gravamos a hora pelo Python (e não pelo relógio do MySQL) porque o
        # bloqueio de login (RN49) compara esta hora com agora(). Assim as duas
        # vêm do mesmo relógio (horário de Brasília, app/datas.py), mesmo que o
        # servidor do banco esteja em outro fuso horário.
        data_hora=agora(),
        tipo=tipo,
        nivel=nivel,
        usuario_id=usuario_id,
        email_tentado=email_tentado,
        acao=acao,
        entidade=entidade,
        entidade_id=entidade_id,
        detalhes=detalhes,
        ip=ip,
    ))


def aplicar_mudancas(objeto, novos_valores):
    """
    Copia os valores novos para o objeto do banco e devolve um texto com o
    que mudou, para o "detalhes" do log de auditoria. Exemplo:
        "nome: Calha FT → Calha FT dianteira; custo_padrao: 150.00 → 155.00"
    Devolve texto vazio quando nada mudou.

    Atenção (RN52): não use com campos sensíveis, como senha_hash ou tokens,
    porque o valor antigo e o novo iriam para o log.
    """
    mudancas = []
    for campo, valor_novo in novos_valores.items():
        valor_antigo = getattr(objeto, campo)
        if valor_antigo != valor_novo:
            mudancas.append(f"{campo}: {valor_antigo} → {valor_novo}")
            setattr(objeto, campo, valor_novo)
    return "; ".join(mudancas)
