-- ===========================================================================
-- Migração: autocadastro de usuários com aprovação
-- ===========================================================================
-- O que muda: usuarios.perfil_id passa a aceitar vazio (NULL).
--   ativo = 1 e perfil_id NULL → cadastro aguardando aprovação
--   ativo = 0 e perfil_id NULL → cadastro recusado (fica no histórico, RN04/RN50)
--
-- Por que um script à parte: o scripts/criar_banco.py usa create_all, que só
-- cria tabelas que ainda não existem; ele NÃO altera uma tabela já criada.
--
-- Os usuários atuais (inclusive o Desenvolvedor) não mudam: todos já têm
-- perfil, e o MODIFY só passa a permitir o vazio, sem mexer em nenhum valor.
-- A chave estrangeira usuarios_ibfk_1 continua valendo (NULL é aceito nela).
--
-- Como rodar na AlwaysData (banco dallazem_hibrix):
--   1. Faça o backup antes: painel › Bancos de dados › MySQL › Backups
--      (ou: pelo SSH: mysqldump -h <servidor MySQL> -u <usuário> -p dallazem_hibrix > backup.sql,
--      com o servidor e o usuário que estão no .env de lá)
--   2. Abra o phpMyAdmin do painel, escolha o banco dallazem_hibrix, aba SQL,
--      cole o comando abaixo e execute.
--   3. Confira com:  SHOW CREATE TABLE usuarios;
--      a linha deve ficar  `perfil_id` int(11) DEFAULT NULL
--   4. Só depois publique a versão nova do código.
-- ===========================================================================

ALTER TABLE usuarios MODIFY perfil_id INT(11) NULL;


-- ===========================================================================
-- Para DESFAZER (só se for voltar à versão sem autocadastro)
-- ===========================================================================
-- O NOT NULL só volta se não houver nenhum usuário sem perfil. Veja quais são:
--   SELECT id, nome, email, ativo FROM usuarios WHERE perfil_id IS NULL;
-- Aprove-os pela tela ou dê um perfil a eles; se não tiverem logs, dá para apagar:
--   DELETE FROM usuarios WHERE perfil_id IS NULL;
--   (se der erro de chave estrangeira, é porque têm logs: dê um perfil e inative)
-- Depois:
--   ALTER TABLE usuarios MODIFY perfil_id INT(11) NOT NULL;
