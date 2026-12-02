-- ===========================================================================
-- Migração: baixa das vendas canceladas no sistema da loja (2ERP)
-- ===========================================================================
-- O que muda: nova coluna vendas.baixa_loja_em (DATETIME, pode ficar vazia).
--   baixa_loja_em NULL      → venda cancelada que ainda falta dar baixa
--   baixa_loja_em preenchida → baixa feita nessa data e hora (Brasília)
-- Quem fez a baixa fica no log de auditoria ("venda_baixa_loja"), sem coluna nova.
--
-- Por que um script à parte: o scripts/criar_banco.py usa create_all, que só
-- cria tabelas que ainda não existem; ele NÃO altera uma tabela já criada.
--
-- As vendas atuais não mudam: a coluna nova nasce vazia em todas.
--
-- Como rodar na AlwaysData (banco dallazem_hibrix), no phpMyAdmin, aba SQL:
--   1. Rode o BACKUP (passo 1) e confira que a tabela vendas_backup foi criada.
--   2. Rode o ALTER TABLE (passo 2).
--   3. Rode a CONFERÊNCIA (passo 3).
--   4. Só depois publique a versão nova do código. (O código novo sem a coluna
--      dá erro em todas as telas de vendas, porque o SQLAlchemy procura a coluna.)
-- ===========================================================================

-- 1. BACKUP da tabela (cópia dos dados, sem chaves; serve para conferir/restaurar)
CREATE TABLE vendas_backup AS SELECT * FROM vendas;

-- 2. A coluna nova, logo depois de atualizado_em
ALTER TABLE vendas ADD COLUMN baixa_loja_em DATETIME NULL AFTER atualizado_em;

-- 3. CONFERÊNCIA: deve aparecer a linha  `baixa_loja_em` datetime DEFAULT NULL
SHOW CREATE TABLE vendas;
--    e as duas contagens abaixo devem ser iguais (nenhuma venda se perdeu):
SELECT (SELECT COUNT(*) FROM vendas) AS vendas, (SELECT COUNT(*) FROM vendas_backup) AS backup;

-- Quando tudo estiver funcionando (depois da homologação), o backup pode ser apagado:
--   DROP TABLE vendas_backup;


-- ===========================================================================
-- Para DESFAZER (só se for voltar à versão sem a seção de canceladas)
-- ===========================================================================
-- Primeiro volte o código para a versão anterior; depois:
--   ALTER TABLE vendas DROP COLUMN baixa_loja_em;
-- As baixas registradas continuam no log ("venda_baixa_loja").
