# Sistema ChronoHelp — Banco de Dados

Trabalho final da disciplina de **Banco de Dados** (semestre **2026.1**), desenvolvido no curso de Tecnologias da Informação e Comunicação (TIC) da **Universidade Federal de Santa Catarina (UFSC)**.

O **ChronoHelp** é uma aplicação em linha de comando (CLI) escrita em **Python** e integrada ao **PostgreSQL** para gerenciar cronogramas, disciplinas, sessões de estudo, flashcards e desempenho acadêmico, contando também com relatórios gráficos e geração de materiais de estudo via IA generativa (**Google Gemini**).

## Funcionalidades

- **Administração do banco via menu:** criação (`CREATE`), limpeza (`TRUNCATE`), população com dados de exemplo (`INSERT`) e remoção (`DROP`) de todas as tabelas.
- **Operações CRUD interativas:** consulta (`SELECT`), inserção (`INSERT`), atualização (`UPDATE`) e exclusão (`DELETE`) em qualquer tabela do esquema, utilizando `psycopg2.sql` e queries parametrizadas.
- **Consultas analíticas e gráficos automáticos (`pandas`, `tabulate` e `matplotlib`):**
  1. **Tempo total de estudo por disciplina** (apenas sessões concluídas) — gráfico de barras.
  2. **Desempenho médio por método de estudo** — gráfico de barras.
  3. **Proporção de flashcards por disciplina** — gráfico de pizza.
- **Geração de conteúdo com IA (Google Gemini — `gemini-2.5-flash`):** criação de *Resumos*, *Flashcards* ou *Planos de Estudo* a partir de um tópico cadastrado, com opção de salvar o resultado diretamente na tabela `CONTEUDO_IA`.

## Modelagem do Banco de Dados

O esquema relacional é composto por **10 tabelas**, com chaves primárias, estrangeiras, restrições `UNIQUE` e validações de integridade com `CHECK`:

| Tabela | Descrição |
|---|---|
| `USUARIO` | Estudantes cadastrados (`email` único). |
| `DISCIPLINA` | Disciplinas cursadas por cada usuário, professor e semestre. |
| `TOPICO` | Tópicos de estudo vinculados a cada disciplina. |
| `METODO_ESTUDO` | Métodos disponíveis (`Pomodoro`, `Repetição Espaçada`, `Leitura Ativa`, `Resumo`, `Exercícios`). |
| `CRONOGRAMA` | Cronogramas de estudo por usuário (valida `data_fim >= data_inicio`). |
| `ITEM_CRONOGRAMA` | Agendamento de tópicos dentro de um cronograma (valida `hora_fim > hora_inicio`). |
| `SESSAO_ESTUDO` | Registro de sessões com duração (`tempo_min > 0`) e status (`Planejada`, `Concluída`, `Cancelada`). |
| `CONTEUDO_IA` | Prompts e respostas gerados pela IA (`Resumo`, `Flashcards`, `Plano de Estudo`). |
| `FLASHCARD` | Perguntas e respostas vinculadas a um tópico (e opcionalmente a um registro de `CONTEUDO_IA`). |
| `DESEMPENHO` | Nota (0 a 10), acertos, erros e dificuldade (`Fácil`, `Média`, `Difícil`) de cada sessão. |

## Visualização dos Relatórios

Exemplos de saída gerados pelas consultas analíticas com os dados de demonstração:

### 1. Tempo total de estudo por disciplina
![Tempo Total de Estudo por Disciplina](./gráfico_consulta_1.png)

### 2. Desempenho médio por método de estudo
![Desempenho Médio por Método de Estudo](./grafico_consulta_2.png)

### 3. Proporção de flashcards por disciplina
![Proporção de Flashcards por Disciplina](./gráfico_consulta_3.png)

## Tecnologias Utilizadas

- **Python 3**
- **PostgreSQL**
- **Bibliotecas Python:** `psycopg2` (`psycopg2-binary`), `pandas`, `matplotlib`, `tabulate`, `google-generativeai`

## Estrutura do Projeto

```text
.
├── sistema_chronohelp.py      # Aplicação CLI, schema DDL, inserts, consultas e integração com Gemini
├── Inserts_chronohelp.txt     # Script SQL avulso com massa de dados alternativa de exemplo
├── consultas_chronohelp.txt   # As três consultas analíticas SQL do projeto
├── gráfico_consulta_1.png     # Gráfico gerado pela Consulta 1
├── grafico_consulta_2.png     # Gráfico gerado pela Consulta 2
└── gráfico_consulta_3.png     # Gráfico gerado pela Consulta 3
```

## Como Executar Localmente

### 1. Pré-requisitos
- Python 3 instalado
- Servidor **PostgreSQL** ativo e um banco de dados criado
- (Opcional) Chave de API do Google Gemini para usar a opção de geração de conteúdo com IA

### 2. Clonar o repositório e instalar dependências
```powershell
git clone [https://github.com/Arthurgguimaraes/NOME-DO-REPOSITORIO.git](https://github.com/Arthurgguimaraes/NOME-DO-REPOSITORIO.git)
cd NOME-DO-REPOSITORIO

python -m venv .venv
.venv\Scripts\Activate.ps1

pip install psycopg2-binary pandas matplotlib tabulate google-generativeai
```

### 3. Configurar as variáveis de ambiente
No **PowerShell** (Windows):
```powershell
$env:PGHOST="localhost"
$env:PGPORT="5432"
$env:PGDATABASE="nome_do_seu_banco"
$env:PGUSER="seu_usuario"
$env:PGPASSWORD="sua_senha"
$env:GEMINI_API_KEY="sua_chave_gemini"   # necessária apenas para a opção 8
```

### 4. Executar o sistema
```powershell
python sistema_chronohelp.py
```

Na primeira execução, use as opções do menu nesta ordem:
1. **Opção 9** — Cria todas as tabelas (`CREATE`).
2. **Opção 12** — Popula as tabelas com os dados de exemplo (`INSERT`).
3. **Opções 1–4** — Operações CRUD nas tabelas.
4. **Opções 5–7** — Gera as tabelas formatadas e exibe os gráficos analíticos.
5. **Opção 8** — Gera material de estudo usando Gemini (opcional).

## Aprendizados e Melhorias Futuras

- Adotar `GENERATED ALWAYS AS IDENTITY` / `SERIAL` nas chaves primárias em vez de IDs calculados manualmente.
- Separar a definição do schema, as consultas SQL e a interface CLI em módulos distintos.
- Carregar variáveis de ambiente automaticamente a partir de um arquivo `.env` (mantendo `.env.example` no repositório).
- Adicionar testes automatizados e tratamento específico para entrada de tipos inválidos antes do envio ao banco.

## Autor

**Arthur Garcia Guimarães** — [GitHub](https://github.com/Arthurgguimaraes)  
Projeto acadêmico desenvolvido para a disciplina de Banco de Dados (UFSC — TIC).
