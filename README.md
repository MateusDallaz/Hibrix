# Hibrix

**Gestão de estoque híbrido (físico + dropshipping) para vendedores de marketplace.**

Na véspera da coleta, o Hibrix cruza as vendas do Mercado Livre com as peças devolvidas que estão paradas na loja e informa quais envios vão sair do estoque interno e quais vão por dropshipping.

> Projeto final das UC2 (Práticas DevOps em Projetos Web) e UC3 (Desenvolvimento de Software Apoiado por IA) do curso **Jovem Programador — Fraiburgo**.

| | |
| --- | --- |
| **Aluno** | Mateus — [@MateusDallaz](https://github.com/MateusDallaz) |
| **Primeiro cliente** | CS PEÇAS (e a loja física Super Parts) |
| **Entrega final** | 03/12/2026 |

## Objetivo

A CS PEÇAS vende acessórios automotivos no Mercado Livre por dropshipping, mas as devoluções voltam para a loja física. Quando uma peça devolvida é vendida de novo, ela pode sair da loja sem comprar outra do fornecedor. Hoje esse cruzamento é manual e feito na manhã da coleta. O Hibrix faz isso na véspera, às 16:30, e ainda guarda o histórico de cada peça física.

## Tecnologias

| Área | Tecnologia |
| --- | --- |
| Backend | Python 3 + FastAPI, páginas com Jinja2 |
| Banco de dados | MySQL / MariaDB com SQLAlchemy (driver PyMySQL) |
| Front-end | HTML, CSS e JavaScript |
| Senhas | PBKDF2 com SHA-512, salt e iterações (`hashlib`) |
| Bibliotecas | openpyxl, httpx, holidays, python-dotenv |
| Versionamento | Git e GitHub |
| Publicação | AlwaysData |

## Principais funcionalidades

- Lista "Envios de amanhã": o que sai do estoque interno e o que vai por drop
- Sincronização das vendas das contas do Mercado Livre pela API, com importação por planilha e cadastro manual como alternativa
- Controle de cada peça física, com alerta quando a mesma unidade volta pela segunda vez
- Registro de devoluções vinculadas à venda de origem
- Valor do estoque por fornecedor e total
- Venda de balcão da Super Parts
- Perfis com permissões personalizáveis (Desenvolvedor, Administrador, Vendedor)
- Log de acessos, segurança e auditoria; bloqueio após 5 logins errados

## Estrutura do projeto

```
hibrix/
├── app/
│   ├── main.py          # cria a aplicação FastAPI e registra as rotas
│   ├── config.py        # lê as variáveis de ambiente (.env)
│   ├── database.py      # conexão SQLAlchemy e controle de transações
│   ├── models.py        # as 13 tabelas do banco
│   ├── security.py      # hash e verificação de senhas (PBKDF2-SHA512)
│   ├── routes/          # rotas agrupadas por tela/assunto
│   ├── services/        # regras de negócio (RN)
│   └── validations/     # validações feitas no servidor
├── scripts/
│   └── criar_banco.py   # cria tabelas e dados iniciais
├── sql/
│   └── schema.sql       # SQL das tabelas (documentação / phpMyAdmin)
├── static/              # CSS, JS e imagens
├── templates/           # páginas HTML (Jinja2)
├── docs/                # exportação do Miro e registro de uso da IA
├── .env.example         # modelo das variáveis de ambiente (sem valores reais)
├── .gitignore
├── requirements.txt
└── README.md
```

## Como rodar localmente

```bash
# 1. Criar e ativar o ambiente virtual
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux/Mac

# 2. Instalar as dependências
pip install -r requirements.txt

# 3. Criar o .env a partir do modelo e preencher
#    (SECRET_KEY é obrigatória: python -c "import secrets; print(secrets.token_hex(32))")
copy .env.example .env          # Windows
cp .env.example .env            # Linux/Mac

# 4. Criar as tabelas e os dados iniciais (pede o seu usuário Desenvolvedor)
python -m scripts.criar_banco

# 5. Subir a aplicação
python -m uvicorn app.main:app --reload
```

> Use `python -m uvicorn` em vez de só `uvicorn`. No Windows 11, o Controle Inteligente de Aplicativos pode bloquear o `uvicorn.exe` criado dentro do `.venv`; chamando pelo Python, funciona em qualquer máquina.

Abra http://127.0.0.1:8000. A rota `/saude` mostra se a aplicação e o banco estão respondendo.

## Recuperar o acesso de Desenvolvedor

O perfil Desenvolvedor não pode ser editado pela tela. Se a senha for perdida, o procedimento é feito direto no servidor, com o `.env` configurado:

1. Gere o hash da nova senha:

   ```bash
   python -c "from app.security import gerar_hash_senha; print(gerar_hash_senha('NOVA_SENHA'))"
   ```

2. No MySQL, grave o hash no usuário Desenvolvedor:

   ```sql
   UPDATE usuarios SET senha_hash = '<hash gerado>', ativo = 1
   WHERE perfil_id = (SELECT id FROM perfis WHERE nome = 'Desenvolvedor');
   ```

3. Apague o comando do passo 1 do histórico do terminal, porque ele contém a senha.

## Documentação

- **Planejamento completo** (requisitos, regras, jornadas, fluxogramas, telas e banco): `docs/miro-export.pdf`
- **Registro do uso de IA:** `docs/registro-ia.md`

## Uso de IA

A IA (Claude) apoiou o planejamento, a revisão de código e a documentação. As decisões de regra de negócio, escopo e arquitetura foram tomadas pelo aluno depois de analisar as sugestões, e cada uso relevante está registrado em `docs/registro-ia.md`.

---

## Link de acesso:

https://dallazem.alwaysdata.net/

---

Desenvolvido por **Mateus** como projeto final do Jovem Programador — Fraiburgo, 2026.
