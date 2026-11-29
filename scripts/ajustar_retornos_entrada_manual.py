"""
Corrige as peças antigas da entrada manual para contarem 1 retorno (RN18).

Até a v1.1.2 a entrada manual (estoque_service.dar_entrada) criava as peças
com 0 retornos. Como todo o estoque físico da loja é de peças que já voltaram
de uma venda, elas passam a valer 1 retorno, igual às peças novas da entrada.

Como achar essas peças com segurança: só a entrada manual criava peça com
0 retornos. A devolução sempre grava 1 ou mais (soma 1 na peça que voltou, ou
cria a peça da venda drop já com 1). Então "qtd_retornos = 0" = entrada manual.

Como rodar (na pasta raiz do projeto, com o .env do banco que será corrigido):

    python -m scripts.ajustar_retornos_entrada_manual            → só LISTA, não grava nada
    python -m scripts.ajustar_retornos_entrada_manual --aplicar  → grava a correção

Com --aplicar, a mudança e o log de auditoria vão na mesma transação: se der
qualquer erro, nada é gravado (RN22, RN53). Rodar de novo não muda nada,
porque não sobra peça com 0 retornos.
"""
import sys

from sqlalchemy.orm import joinedload

from app.database import transacao
from app.models import Peca, Perfil, Usuario
from app.services.log_service import registrar_log


def main():
    aplicar = "--aplicar" in sys.argv

    with transacao() as sessao:
        pecas = (
            sessao.query(Peca)
            .options(joinedload(Peca.produto))
            .filter(Peca.qtd_retornos == 0)
            .order_by(Peca.id)
            .all()
        )

        if not pecas:
            print("Nenhuma peça com 0 retornos. Nada a corrigir.")
            return

        print(f"{len(pecas)} peça(s) com 0 retornos (vindas da entrada manual):")
        for peca in pecas:
            print(f"  peça {peca.id:>6}  {peca.produto.codigo_interno:<15} status {peca.status}")

        if not aplicar:
            print("\nNada foi gravado. Para corrigir, rode de novo com --aplicar.")
            return

        for peca in pecas:
            peca.qtd_retornos = 1

        # O log fica no nome do Desenvolvedor, que é quem roda os scripts (RN42)
        desenvolvedor = (
            sessao.query(Usuario).join(Perfil)
            .filter(Perfil.nivel == 1).order_by(Usuario.id).first()
        )
        ids = [peca.id for peca in pecas]
        registrar_log(sessao, "auditoria", "pecas_retornos_ajustados",
                      usuario_id=desenvolvedor.id if desenvolvedor else None,
                      entidade="pecas",
                      detalhes=f"script ajustar_retornos_entrada_manual: {len(ids)} peça(s) "
                               f"da entrada manual de 0 para 1 retorno (RN18); ids "
                               + ", ".join(map(str, ids)))
        print(f"\n{len(ids)} peça(s) corrigida(s) para 1 retorno. Log de auditoria gravado.")


if __name__ == "__main__":
    main()
