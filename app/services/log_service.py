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
from datetime import datetime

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
        # bloqueio de login (RN49) compara esta hora com datetime.now().
        # Assim as duas horas vêm do mesmo relógio, mesmo que o servidor do
        # banco esteja em outro fuso horário.
        data_hora=datetime.now(),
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
