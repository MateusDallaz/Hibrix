# Registro do uso de IA — Hibrix

Registro exigido pela UC3: o que foi pedido à IA, o que ela sugeriu, o que o aluno decidiu e como testou.

### 2026-11-13 — Nome do sistema
- **Necessidade:** escolher um nome comercializável, sem prender o sistema ao Mercado Livre.
- **Uso da IA:** pedi sugestões de nomes ligados a estoque híbrido, devoluções e fluxo.
- **Sugestão recebida:** listas com Rebote, Origo, Fluxa, Hibra, Hibrix e outros.
- **Decisão do aluno:** escolhi Hibrix. Descartei Origo (empresas de software com o mesmo nome) e Hibra (domínio já registrado).
- **Teste:** conferi hibrix.com.br no registro.br (disponível) e a marca no INPI (nada encontrado).

### 2026-11-13 — Estrutura inicial do projeto
- **Necessidade:** organizar as pastas do projeto em FastAPI.
- **Uso da IA:** pedi a estrutura inicial seguindo as diretrizes do curso.
- **Sugestão recebida:** pastas app/routes, services, validations, templates, static, docs; senhas com PBKDF2-SHA512; acesso ao banco com SQL escrito à mão (PyMySQL).
- **Decisão do aluno:**
- **Teste:**

### 2026-11-26 — Banco de dados com SQLAlchemy
- **Necessidade:** criar as 13 tabelas aprovadas no Miro.
- **Uso da IA:** pedi os models e o script de criação do banco.
- **Sugestão recebida:** models em SQLAlchemy com PK, FK, únicos e CHECKs; script que cria tabelas, permissões, perfis, fornecedores e o usuário Desenvolvedor; remoção da coluna senha_salt (o salt já vai dentro de senha_hash).
- **Decisão do aluno:** troquei o SQL escrito à mão pelo SQLAlchemy, como aprendi no curso. (completar: aceitou a remoção do senha_salt?)
- **Teste:**

<!-- Modelo para novas entradas:
### AAAA-MM-DD — <assunto>
- **Necessidade:**
- **Uso da IA:**
- **Sugestão recebida:**
- **Decisão do aluno:**
- **Teste:**
-->
