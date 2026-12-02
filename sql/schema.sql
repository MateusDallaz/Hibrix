-- Hibrix — estrutura do banco (13 tabelas)
-- Gerado a partir de app/models.py. A fonte oficial são os models:
-- para criar o banco use  python -m scripts.criar_banco  (cria tabelas + dados iniciais).
-- Este arquivo serve como documentação e para conferir no phpMyAdmin/Workbench.

-- As tabelas estão em ordem alfabética; desligar a checagem de FK permite
-- criar uma tabela que aponta para outra que ainda vem depois.
SET FOREIGN_KEY_CHECKS = 0;

CREATE TABLE `alocacoes` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `venda_id` int(11) NOT NULL,
  `peca_id` int(11) NOT NULL,
  `data_reserva` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_alocacoes_venda_peca` (`venda_id`,`peca_id`),
  KEY `ix_alocacoes_peca_id` (`peca_id`),
  CONSTRAINT `alocacoes_ibfk_1` FOREIGN KEY (`venda_id`) REFERENCES `vendas` (`id`),
  CONSTRAINT `alocacoes_ibfk_2` FOREIGN KEY (`peca_id`) REFERENCES `pecas` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `contas_ml` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `apelido` varchar(50) NOT NULL,
  `seller_id` bigint(20) NOT NULL,
  `access_token` text DEFAULT NULL,
  `refresh_token` text DEFAULT NULL,
  `expira_em` datetime DEFAULT NULL,
  `ativa` tinyint(1) NOT NULL,
  `usuario_id` int(11) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `apelido` (`apelido`),
  UNIQUE KEY `seller_id` (`seller_id`),
  KEY `usuario_id` (`usuario_id`),
  CONSTRAINT `contas_ml_ibfk_1` FOREIGN KEY (`usuario_id`) REFERENCES `usuarios` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `devolucoes` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `venda_id` int(11) NOT NULL,
  `peca_id` int(11) NOT NULL,
  `usuario_id` int(11) NOT NULL,
  `motivo` varchar(200) NOT NULL,
  `condicao` enum('apta','avariada') NOT NULL,
  `descricao_avaria` text DEFAULT NULL,
  `data_entrada` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`),
  KEY `venda_id` (`venda_id`),
  KEY `peca_id` (`peca_id`),
  KEY `usuario_id` (`usuario_id`),
  CONSTRAINT `devolucoes_ibfk_1` FOREIGN KEY (`venda_id`) REFERENCES `vendas` (`id`),
  CONSTRAINT `devolucoes_ibfk_2` FOREIGN KEY (`peca_id`) REFERENCES `pecas` (`id`),
  CONSTRAINT `devolucoes_ibfk_3` FOREIGN KEY (`usuario_id`) REFERENCES `usuarios` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `fornecedores` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `nome` varchar(100) NOT NULL,
  `contato` varchar(150) DEFAULT NULL,
  `ativo` tinyint(1) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `nome` (`nome`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `importacoes` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `origem` enum('api','planilha','manual') NOT NULL,
  `data_hora` datetime NOT NULL DEFAULT current_timestamp(),
  `qtd_importadas` int(11) NOT NULL,
  `qtd_ignoradas` int(11) NOT NULL,
  `relatorio` text DEFAULT NULL,
  `conta_ml_id` int(11) DEFAULT NULL,
  `usuario_id` int(11) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `conta_ml_id` (`conta_ml_id`),
  KEY `usuario_id` (`usuario_id`),
  CONSTRAINT `importacoes_ibfk_1` FOREIGN KEY (`conta_ml_id`) REFERENCES `contas_ml` (`id`),
  CONSTRAINT `importacoes_ibfk_2` FOREIGN KEY (`usuario_id`) REFERENCES `usuarios` (`id`),
  CONSTRAINT `ck_importacoes_qtds` CHECK (`qtd_importadas` >= 0 and `qtd_ignoradas` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `logs` (
  `id` bigint(20) NOT NULL AUTO_INCREMENT,
  `data_hora` datetime NOT NULL DEFAULT current_timestamp(),
  `tipo` enum('auditoria','acesso','seguranca') NOT NULL,
  `nivel` enum('info','aviso','critico') NOT NULL,
  `usuario_id` int(11) DEFAULT NULL,
  `email_tentado` varchar(120) DEFAULT NULL,
  `acao` varchar(60) NOT NULL,
  `entidade` varchar(40) DEFAULT NULL,
  `entidade_id` int(11) DEFAULT NULL,
  `detalhes` text DEFAULT NULL,
  `ip` varchar(45) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `usuario_id` (`usuario_id`),
  KEY `ix_logs_email_data` (`email_tentado`,`data_hora`),
  CONSTRAINT `logs_ibfk_1` FOREIGN KEY (`usuario_id`) REFERENCES `usuarios` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `pecas` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `produto_id` int(11) NOT NULL,
  `custo` decimal(10,2) NOT NULL,
  `status` enum('disponivel','reservada','enviada','vendida_balcao','avariada','bloqueada') NOT NULL,
  `descricao_avaria` text DEFAULT NULL,
  `qtd_retornos` int(11) NOT NULL,
  `data_entrada` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`),
  KEY `produto_id` (`produto_id`),
  KEY `ix_pecas_status` (`status`),
  CONSTRAINT `pecas_ibfk_1` FOREIGN KEY (`produto_id`) REFERENCES `produtos` (`id`),
  CONSTRAINT `ck_pecas_custo` CHECK (`custo` > 0),
  CONSTRAINT `ck_pecas_qtd_retornos` CHECK (`qtd_retornos` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `perfil_permissoes` (
  `perfil_id` int(11) NOT NULL,
  `permissao_id` int(11) NOT NULL,
  PRIMARY KEY (`perfil_id`,`permissao_id`),
  KEY `permissao_id` (`permissao_id`),
  CONSTRAINT `perfil_permissoes_ibfk_1` FOREIGN KEY (`perfil_id`) REFERENCES `perfis` (`id`),
  CONSTRAINT `perfil_permissoes_ibfk_2` FOREIGN KEY (`permissao_id`) REFERENCES `permissoes` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `perfis` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `nome` varchar(50) NOT NULL,
  `nivel` smallint(6) NOT NULL,
  `tela_inicial` varchar(30) NOT NULL,
  `ativo` tinyint(1) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `nome` (`nome`),
  CONSTRAINT `ck_perfis_nivel` CHECK (`nivel` between 1 and 3)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `permissoes` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `codigo` varchar(50) NOT NULL,
  `descricao` varchar(120) NOT NULL,
  `area` varchar(30) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `codigo` (`codigo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `produtos` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `codigo_interno` varchar(30) NOT NULL,
  `codigo_fabricante` varchar(30) NOT NULL,
  `nome` varchar(150) NOT NULL,
  `modelo` enum('Brucke','Reforcel') DEFAULT NULL,
  `sob_encomenda` tinyint(1) NOT NULL,
  `custo_padrao` decimal(10,2) NOT NULL,
  `fornecedor_id` int(11) NOT NULL,
  `ativo` tinyint(1) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_produtos_fornecedor_codfab` (`fornecedor_id`,`codigo_fabricante`),
  UNIQUE KEY `codigo_interno` (`codigo_interno`),
  KEY `ix_produtos_codigo_fabricante` (`codigo_fabricante`),
  CONSTRAINT `produtos_ibfk_1` FOREIGN KEY (`fornecedor_id`) REFERENCES `fornecedores` (`id`),
  CONSTRAINT `ck_produtos_custo_padrao` CHECK (`custo_padrao` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `usuarios` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `nome` varchar(100) NOT NULL,
  `email` varchar(120) NOT NULL,
  `senha_hash` varchar(255) NOT NULL,
  `perfil_id` int(11) DEFAULT NULL,
  `ativo` tinyint(1) NOT NULL,
  `criado_em` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`),
  UNIQUE KEY `email` (`email`),
  KEY `perfil_id` (`perfil_id`),
  CONSTRAINT `usuarios_ibfk_1` FOREIGN KEY (`perfil_id`) REFERENCES `perfis` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE `vendas` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `canal` enum('ml','balcao') NOT NULL,
  `pedido_ml` bigint(20) DEFAULT NULL,
  `pack_id` bigint(20) DEFAULT NULL,
  `sku_venda` varchar(30) DEFAULT NULL,
  `quantidade` int(11) NOT NULL,
  `data_venda` datetime NOT NULL,
  `data_limite_envio` date DEFAULT NULL,
  `origem_envio` enum('a_definir','interno','drop') NOT NULL,
  `status` enum('pendente','separada','pedida_fornecedor','enviada','cancelada','concluida') NOT NULL,
  `produto_id` int(11) DEFAULT NULL,
  `importacao_id` int(11) DEFAULT NULL,
  `conta_ml_id` int(11) DEFAULT NULL,
  `usuario_id` int(11) DEFAULT NULL,
  `criado_em` datetime NOT NULL DEFAULT current_timestamp(),
  `atualizado_em` datetime NOT NULL DEFAULT current_timestamp(),
  `baixa_loja_em` datetime DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `pedido_ml` (`pedido_ml`),
  KEY `produto_id` (`produto_id`),
  KEY `importacao_id` (`importacao_id`),
  KEY `conta_ml_id` (`conta_ml_id`),
  KEY `usuario_id` (`usuario_id`),
  KEY `ix_vendas_pack_id` (`pack_id`),
  KEY `ix_vendas_status_data_limite` (`status`,`data_limite_envio`),
  CONSTRAINT `vendas_ibfk_1` FOREIGN KEY (`produto_id`) REFERENCES `produtos` (`id`),
  CONSTRAINT `vendas_ibfk_2` FOREIGN KEY (`importacao_id`) REFERENCES `importacoes` (`id`),
  CONSTRAINT `vendas_ibfk_3` FOREIGN KEY (`conta_ml_id`) REFERENCES `contas_ml` (`id`),
  CONSTRAINT `vendas_ibfk_4` FOREIGN KEY (`usuario_id`) REFERENCES `usuarios` (`id`),
  CONSTRAINT `ck_vendas_quantidade` CHECK (`quantidade` >= 1),
  CONSTRAINT `ck_vendas_data_limite` CHECK (`data_limite_envio` is null or `data_limite_envio` >= cast(`data_venda` as date))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET FOREIGN_KEY_CHECKS = 1;
