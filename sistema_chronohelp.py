import os
import psycopg2
import pandas as pd
import matplotlib.pyplot as plt
from tabulate import tabulate
from psycopg2 import errors, sql
import google.generativeai as genai

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)

# -----------------------------------------------------------------------------
# Configuração da conexão
# -----------------------------------------------------------------------------
DB_CONFIG = {
    "host": os.getenv("PGHOST", "localhost"),
    "port": os.getenv("PGPORT", "5432"),
    "database": os.getenv("PGDATABASE", "NomedoBD"),
    "user": os.getenv("PGUSER", "NomedoUser"),
    "password": os.getenv("PGPASSWORD", "SenhadoBD"),
}


# -----------------------------------------------------------------------------
# Schema do banco de dados
# -----------------------------------------------------------------------------
tables = {
    "USUARIO": (
        """
        CREATE TABLE USUARIO (
            id_usuario integer PRIMARY KEY NOT NULL,
            nome varchar(100) NOT NULL,
            email varchar(100) NOT NULL,
            UNIQUE(email)
        )
        """
    ),
    "DISCIPLINA": (
        """
        CREATE TABLE DISCIPLINA (
            id_disciplina integer PRIMARY KEY NOT NULL,
            id_usuario integer NOT NULL,
            nome varchar(100) NOT NULL,
            professor varchar(100),
            semestre varchar(20),
            FOREIGN KEY(id_usuario) REFERENCES USUARIO (id_usuario)
        )
        """
    ),
    "TOPICO": (
        """
        CREATE TABLE TOPICO (
            id_topico integer PRIMARY KEY NOT NULL,
            id_disciplina integer NOT NULL,
            titulo varchar(100) NOT NULL,
            descricao text,
            FOREIGN KEY(id_disciplina) REFERENCES DISCIPLINA (id_disciplina)
        )
        """
    ),
    "METODO_ESTUDO": (
        """
        CREATE TABLE METODO_ESTUDO (
            id_metodo integer PRIMARY KEY NOT NULL,
            nome varchar(50) NOT NULL,
            descricao text,
            CHECK (nome in ('Pomodoro', 'Repetição Espaçada', 'Leitura Ativa', 'Resumo', 'Exercícios'))
        )
        """
    ),
    "CRONOGRAMA": (
        """
        CREATE TABLE CRONOGRAMA (
            id_cronograma integer PRIMARY KEY NOT NULL,
            id_usuario integer NOT NULL,
            nome varchar(100) NOT NULL,
            data_inicio date NOT NULL,
            data_fim date,
            FOREIGN KEY(id_usuario) REFERENCES USUARIO (id_usuario),
            CHECK (data_fim IS NULL OR data_fim >= data_inicio)
        )
        """
    ),
    "ITEM_CRONOGRAMA": (
        """
        CREATE TABLE ITEM_CRONOGRAMA (
            id_item integer PRIMARY KEY NOT NULL,
            id_cronograma integer NOT NULL,
            id_topico integer NOT NULL,
            data_estudo date NOT NULL,
            hora_inicio time,
            hora_fim time,
            FOREIGN KEY(id_cronograma) REFERENCES CRONOGRAMA (id_cronograma),
            FOREIGN KEY(id_topico) REFERENCES TOPICO (id_topico),
            CHECK (hora_fim IS NULL OR hora_inicio IS NULL OR hora_fim > hora_inicio)
        )
        """
    ),
    "SESSAO_ESTUDO": (
        """
        CREATE TABLE SESSAO_ESTUDO (
            id_sessao integer PRIMARY KEY NOT NULL,
            id_usuario integer NOT NULL,
            id_topico integer NOT NULL,
            id_metodo integer NOT NULL,
            data_sessao date NOT NULL,
            tempo_min integer NOT NULL,
            status varchar(20) NOT NULL,
            observacao text,
            FOREIGN KEY(id_usuario) REFERENCES USUARIO (id_usuario),
            FOREIGN KEY(id_topico) REFERENCES TOPICO (id_topico),
            FOREIGN KEY(id_metodo) REFERENCES METODO_ESTUDO (id_metodo),
            CHECK (tempo_min > 0),
            CHECK (status in ('Planejada', 'Concluída', 'Cancelada'))
        )
        """
    ),
    "CONTEUDO_IA": (
        """
        CREATE TABLE CONTEUDO_IA (
            id_conteudo integer PRIMARY KEY NOT NULL,
            id_topico integer NOT NULL,
            tipo varchar(30) NOT NULL,
            prompt text NOT NULL,
            resultado text NOT NULL,
            FOREIGN KEY(id_topico) REFERENCES TOPICO (id_topico),
            CHECK (tipo in ('Resumo', 'Flashcards', 'Plano de Estudo'))
        )
        """
    ),
    "FLASHCARD": (
        """
        CREATE TABLE FLASHCARD (
            id_flashcard integer PRIMARY KEY NOT NULL,
            id_topico integer NOT NULL,
            id_conteudo integer,
            pergunta text NOT NULL,
            resposta text NOT NULL,
            FOREIGN KEY(id_topico) REFERENCES TOPICO (id_topico),
            FOREIGN KEY(id_conteudo) REFERENCES CONTEUDO_IA (id_conteudo)
        )
        """
    ),
    "DESEMPENHO": (
        """
        CREATE TABLE DESEMPENHO (
            id_desempenho integer PRIMARY KEY NOT NULL,
            id_sessao integer NOT NULL,
            nota numeric(4,2),
            acertos integer,
            erros integer,
            dificuldade varchar(20),
            FOREIGN KEY(id_sessao) REFERENCES SESSAO_ESTUDO (id_sessao),
            CHECK (nota IS NULL OR (nota >= 0 AND nota <= 10)),
            CHECK (acertos IS NULL OR acertos >= 0),
            CHECK (erros IS NULL OR erros >= 0),
            CHECK (dificuldade IS NULL OR dificuldade in ('Fácil', 'Média', 'Difícil'))
        )
        """
    ),
}


table_columns = {
    "USUARIO": ["id_usuario", "nome", "email"],
    "DISCIPLINA": ["id_disciplina", "id_usuario", "nome", "professor", "semestre"],
    "TOPICO": ["id_topico", "id_disciplina", "titulo", "descricao"],
    "METODO_ESTUDO": ["id_metodo", "nome", "descricao"],
    "CRONOGRAMA": ["id_cronograma", "id_usuario", "nome", "data_inicio", "data_fim"],
    "ITEM_CRONOGRAMA": ["id_item", "id_cronograma", "id_topico", "data_estudo", "hora_inicio", "hora_fim"],
    "SESSAO_ESTUDO": ["id_sessao", "id_usuario", "id_topico", "id_metodo", "data_sessao", "tempo_min", "status", "observacao"],
    "CONTEUDO_IA": ["id_conteudo", "id_topico", "tipo", "prompt", "resultado"],
    "FLASHCARD": ["id_flashcard", "id_topico", "id_conteudo", "pergunta", "resposta"],
    "DESEMPENHO": ["id_desempenho", "id_sessao", "nota", "acertos", "erros", "dificuldade"],
}


# -----------------------------------------------------------------------------
# Inserts de exemplo
# -----------------------------------------------------------------------------
inserts = {
    "USUARIO": (
        """
        INSERT INTO USUARIO (id_usuario, nome, email) VALUES
            (1, 'Mariana Souza', 'mariana@email.com'),
            (2, 'Pedro Almeida', 'pedro@email.com'),
        """
    ),
    "DISCIPLINA": (
        """
        INSERT INTO DISCIPLINA (id_disciplina, id_usuario, nome, professor, semestre) VALUES
            (1, 1, 'Banco de Dados', 'Antônio', '2026.1'),
            (2, 1, 'Programação em Python', 'Felipe', '2026.1'),
            (3, 1, 'Estruturas de Dados', 'Gustavo', '2026.1'),
            (4, 2, 'Engenharia de Software', 'Angela', '2026.1'),
            (5, 2, 'Inteligência Artificial', 'João', '2026.1'),
            (6, 3, 'Redes de Computadores', 'Fernando', '2026.1')
        """
    ),
    "TOPICO": (
        """
        INSERT INTO TOPICO (id_topico, id_disciplina, titulo, descricao) VALUES
            (1, 1, 'Modelo Entidade-Relacionamento', 'Conceitos de entidades, atributos e relacionamentos.'),
            (2, 1, 'Modelo Relacional', 'Transformação do modelo conceitual para tabelas.'),
            (3, 1, 'SQL DDL e DML', 'Comandos CREATE, INSERT, UPDATE, DELETE e SELECT.'),
            (4, 2, 'Funções em Python', 'Criação e uso de funções.'),
            (5, 2, 'Conexão com PostgreSQL', 'Uso de bibliotecas para conectar Python ao banco.'),
            (6, 3, 'Listas e Pilhas', 'Estruturas lineares e operações básicas.'),
            (7, 3, 'Árvores Binárias', 'Estrutura hierárquica e percursos.'),
            (8, 4, 'Requisitos de Software', 'Levantamento e documentação de requisitos.'),
            (9, 4, 'Casos de Uso', 'Representação das interações entre usuário e sistema.'),
            (10, 5, 'LLMs', 'Uso de modelos de linguagem em aplicações.'),
            (11, 5, 'Embeddings', 'Representação vetorial de textos.'),
            (12, 6, 'Modelo OSI', 'Camadas e funções do modelo OSI.')
        """
    ),
    "METODO_ESTUDO": (
        """
        INSERT INTO METODO_ESTUDO (id_metodo, nome, descricao) VALUES
            (1, 'Pomodoro', 'Estudo dividido em blocos de foco com pequenas pausas.'),
            (2, 'Repetição Espaçada', 'Revisões programadas para reforçar a memorização.'),
            (3, 'Leitura Ativa', 'Leitura com anotações, perguntas e marcações.'),
            (4, 'Resumo', 'Produção de sínteses do conteúdo estudado.'),
            (5, 'Exercícios', 'Resolução de questões para fixação e avaliação.')
        """
    ),
    "CRONOGRAMA": (
        """
        INSERT INTO CRONOGRAMA (id_cronograma, id_usuario, nome, data_inicio, data_fim) VALUES
            (1, 1, 'Cronograma Arthur - 2026.1', '2026-03-01', '2026-06-30'),
            (2, 2, 'Cronograma Mariana - 2026.1', '2026-03-01', '2026-06-30'),
            (3, 3, 'Cronograma Pedro - Redes', '2026-03-10', '2026-05-20')
        """
    ),
    "ITEM_CRONOGRAMA": (
        """
        INSERT INTO ITEM_CRONOGRAMA (id_item, id_cronograma, id_topico, data_estudo, hora_inicio, hora_fim) VALUES
            (1, 1, 1, '2026-03-03', '19:00', '20:00'),
            (2, 1, 2, '2026-03-05', '19:00', '20:30'),
            (3, 1, 3, '2026-03-08', '14:00', '15:30'),
            (4, 1, 4, '2026-03-10', '20:00', '21:00'),
            (5, 1, 6, '2026-03-15', '18:00', '19:00'),
            (6, 2, 8, '2026-03-20', '19:30', '20:30'),
            (7, 2, 10, '2026-03-24', '17:00', '18:00'),
            (8, 3, 12, '2026-03-28', '09:00', '10:00')
        """
    ),
    "SESSAO_ESTUDO": (
        """
        INSERT INTO SESSAO_ESTUDO (id_sessao, id_usuario, id_topico, id_metodo, data_sessao, tempo_min, status, observacao) VALUES
            (1, 1, 1, 1, '2026-03-03', 50, 'Concluída', 'Revisão inicial do modelo ER.'),
            (2, 1, 2, 5, '2026-03-05', 70, 'Concluída', 'Exercícios de transformação para o modelo relacional.'),
            (3, 1, 3, 5, '2026-03-08', 80, 'Concluída', 'Prática de CREATE, INSERT, UPDATE e DELETE.'),
            (4, 1, 4, 1, '2026-03-10', 45, 'Concluída', 'Funções com parâmetros e retorno.'),
            (5, 1, 5, 3, '2026-03-12', 60, 'Planejada', 'Leitura sobre conexão com PostgreSQL.'),
            (6, 1, 6, 4, '2026-03-15', 40, 'Concluída', 'Resumo sobre pilhas.'),
            (7, 1, 7, 5, '2026-03-18', 55, 'Concluída', 'Exercícios de árvores binárias.'),
            (8, 2, 8, 3, '2026-03-20', 50, 'Concluída', 'Leitura ativa sobre requisitos.'),
            (9, 2, 10, 2, '2026-03-24', 45, 'Concluída', 'Revisão espaçada sobre LLMs.'),
            (10, 3, 12, 1, '2026-03-28', 30, 'Cancelada', 'Sessão cancelada por conflito de horário.'),
            (11, 2, 11, 2, '2026-04-01', 40, 'Concluída', 'Revisão de embeddings.')
        """
    ),
    "CONTEUDO_IA": (
        """
        INSERT INTO CONTEUDO_IA (id_conteudo, id_topico, tipo, prompt, resultado) VALUES
            (1, 1, 'Resumo', 'Gere um resumo sobre modelo entidade-relacionamento.', 'Resumo sobre entidades, atributos, relacionamentos e cardinalidades.'),
            (2, 3, 'Flashcards', 'Gere flashcards sobre comandos SQL DDL e DML.', 'Conjunto de perguntas e respostas sobre CREATE, INSERT, UPDATE, DELETE e SELECT.'),
            (3, 10, 'Plano de Estudo', 'Monte um plano de estudo sobre LLMs.', 'Plano semanal com leitura, revisão e exercícios sobre modelos de linguagem.')
        """
    ),
    "FLASHCARD": (
        """
        INSERT INTO FLASHCARD (id_flashcard, id_topico, id_conteudo, pergunta, resposta) VALUES
            (1, 1, NULL, 'O que é uma entidade em um modelo ER?', 'É um objeto ou conceito do mundo real que pode ser identificado no sistema.'),
            (2, 1, NULL, 'O que é um relacionamento?', 'É uma associação entre duas ou mais entidades.'),
            (3, 2, NULL, 'O que é uma chave primária?', 'É o atributo que identifica de forma única cada registro de uma tabela.'),
            (4, 2, NULL, 'O que é uma chave estrangeira?', 'É um atributo que referencia a chave primária de outra tabela.'),
            (5, 3, 2, 'Qual comando SQL cria uma tabela?', 'CREATE TABLE.'),
            (6, 3, 2, 'Qual comando SQL altera dados cadastrados?', 'UPDATE.'),
            (7, 4, NULL, 'Para que serve uma função em Python?', 'Para organizar e reutilizar blocos de código.'),
            (8, 5, NULL, 'Qual biblioteca pode conectar Python ao PostgreSQL?', 'psycopg2.'),
            (9, 6, NULL, 'O que é uma pilha?', 'É uma estrutura de dados do tipo LIFO.'),
            (10, 10, NULL, 'O que é um LLM?', 'É um modelo de linguagem treinado para compreender e gerar texto.'),
            (11, 11, NULL, 'O que são embeddings?', 'São representações numéricas de dados em formato vetorial.'),
            (12, 12, NULL, 'Quantas camadas possui o modelo OSI?', 'Sete camadas.')
        """
    ),
    "DESEMPENHO": (
        """
        INSERT INTO DESEMPENHO (id_desempenho, id_sessao, nota, acertos, erros, dificuldade) VALUES
            (1, 1, 8.50, 8, 2, 'Média'),
            (2, 2, 9.00, 9, 1, 'Fácil'),
            (3, 3, 7.50, 7, 3, 'Média'),
            (4, 4, 8.00, 8, 2, 'Fácil'),
            (5, 6, 7.00, 6, 4, 'Difícil'),
            (6, 7, 8.75, 9, 1, 'Média'),
            (7, 8, 8.25, 8, 2, 'Média'),
            (8, 9, 6.50, 6, 4, 'Difícil'),
            (9, 11, 7.75, 7, 3, 'Média')
        """
    ),
}
drop = {
    "DESEMPENHO": "DROP TABLE IF EXISTS DESEMPENHO",
    "FLASHCARD": "DROP TABLE IF EXISTS FLASHCARD",
    "CONTEUDO_IA": "DROP TABLE IF EXISTS CONTEUDO_IA",
    "SESSAO_ESTUDO": "DROP TABLE IF EXISTS SESSAO_ESTUDO",
    "ITEM_CRONOGRAMA": "DROP TABLE IF EXISTS ITEM_CRONOGRAMA",
    "CRONOGRAMA": "DROP TABLE IF EXISTS CRONOGRAMA",
    "TOPICO": "DROP TABLE IF EXISTS TOPICO",
    "METODO_ESTUDO": "DROP TABLE IF EXISTS METODO_ESTUDO",
    "DISCIPLINA": "DROP TABLE IF EXISTS DISCIPLINA",
    "USUARIO": "DROP TABLE IF EXISTS USUARIO",
}
# -----------------------------------------------------------------------------
# Funções auxiliares
# -----------------------------------------------------------------------------
def connect_chronohelp():
    try:
        cnx = psycopg2.connect(**DB_CONFIG)
        print("Conexão com o PostgreSQL estabelecida com sucesso.")

        cursor = cnx.cursor()
        cursor.execute("SELECT version();")
        db_info = cursor.fetchone()
        print("Versão do servidor PostgreSQL:", db_info[0])

        cursor.execute("SELECT current_database();")
        linha = cursor.fetchone()
        print("Conectado ao banco de dados:", linha[0])

        cursor.close()
        return cnx

    except psycopg2.Error as e:
        print("Erro ao conectar ao PostgreSQL:", e)
        return None


def execute_statement(connect, label, statement):
    cursor = connect.cursor()
    try:
        print(f"{label}: ", end="")
        cursor.execute(statement)
    except psycopg2.Error as e:
        print(e)
        connect.rollback()
    else:
        connect.commit()
        print("OK")
    finally:
        cursor.close()

def print_tabular_e_grafico(cursor, titulo_grafico, coluna_x, coluna_y, tipo='bar'):
    colunas = [desc[0] for desc in cursor.description]
    linhas = cursor.fetchall()

    if not linhas:
        print("Nenhum resultado encontrado.")
        return

    df = pd.DataFrame(linhas, columns=colunas)
    print(f"\n--- TABELA: {titulo_grafico.upper()} ---")
    print(tabulate(df, headers='keys', tablefmt='psql', showindex=False))

    try:
        plt.figure(figsize=(10, 6))
        
        if tipo == 'bar':
            bars = plt.bar(df[coluna_x], df[coluna_y], color='#4C72B0', edgecolor='black')
            plt.ylabel(coluna_y.replace('_', ' ').title())
            plt.xlabel(coluna_x.replace('_', ' ').title())
            
            for bar in bars:
                yval = bar.get_height()
                plt.text(bar.get_x() + bar.get_width()/2, yval + (yval * 0.01), round(yval, 2), ha='center', va='bottom')
                
        elif tipo == 'pie':

            plt.pie(df[coluna_y], labels=df[coluna_x], autopct='%1.1f%%', startangle=140, colors=plt.cm.Paired.colors)
            plt.ylabel('')

        plt.title(titulo_grafico, fontsize=14, fontweight='bold')
        plt.xticks(rotation=45, ha='right')
        plt.tight_layout()
        
        plt.show()
        
    except KeyError as e:
        print(f"\nErro ao gerar gráfico: As colunas {e} não foram encontradas no resultado SQL.")
    except Exception as e:
        print(f"\nErro inesperado ao gerar gráfico: {e}")

def print_result(cursor):
    columns = [desc[0] for desc in cursor.description]
    rows = cursor.fetchall()

    print("Colunas:", columns)
    if not rows:
        print("Nenhum resultado encontrado.")
        return

    for row in rows:
        print(row)

def get_foreign_keys_info():
    return {
        "DISCIPLINA": ["id_usuario"],
        "TOPICO": ["id_disciplina"],
        "CRONOGRAMA": ["id_usuario"],
        "ITEM_CRONOGRAMA": ["id_cronograma", "id_topico"],
        "SESSAO_ESTUDO": ["id_usuario", "id_topico", "id_metodo"],
        "CONTEUDO_IA": ["id_topico"],
        "FLASHCARD": ["id_topico", "id_conteudo"],
        "DESEMPENHO": ["id_sessao"]
    }

def print_tabelas_disponiveis():
    print("\n--- TABELAS DISPONÍVEIS ---")
    for idx, table_name in enumerate(tables.keys(), 1):
        print(f"{idx}. {table_name}")
    return list(tables.keys())

def select_table_by_input(available_tables):
    try:
        escolha = input("\nEscolha o número da tabela (ou 0 para cancelar): ")
        if escolha == '0':
            return None
        idx = int(escolha) - 1
        if 0 <= idx < len(available_tables):
            return available_tables[idx]
        else:
            print("Número de tabela inválido.")
            return None
    except ValueError:
        print("Entrada inválida. Digite um número.")
        return None

# -----------------------------------------------------------------------------
# Funções Criação/Drop/Truncate/Populate
# -----------------------------------------------------------------------------
def drop_all_tables(connect):
    print("\n---DROP DB---")
    for drop_name, drop_description in drop.items():
        execute_statement(connect, f"Drop {drop_name}", drop_description)


def truncate_all_tables(connect):
    print("\n---TRUNCATE ALL TABLES---")
    cursor = connect.cursor()
    try:
        table_identifiers = [sql.Identifier(table_name.lower()) for table_name in tables.keys()]
        query = sql.SQL("TRUNCATE TABLE {} RESTART IDENTITY CASCADE").format(
            sql.SQL(", ").join(table_identifiers)
        )
        cursor.execute(query)
    except psycopg2.Error as e:
        print(e)
        connect.rollback()
    else:
        connect.commit()
        print("Todas as tabelas foram esvaziadas com sucesso.")
    finally:
        cursor.close()


def create_all_tables(connect):
    print("\n---CREATE ALL TABLES---")
    # Criação das tabelas
    cursor = connect.cursor()
    for table_name in tables:
        table_description = tables[table_name]
        try:
            print("Criando tabela {}: ".format(table_name), end="")
            cursor.execute(table_description)
        except errors.DuplicateTable:
            print("A tabela já existe. Ignorando a criação.")
        except psycopg2.Error as e:
            print(e)
        else:
            print("OK")
    connect.commit()
    cursor.close()
def populate_all_tables(connect):
    print("\n---populate_all_tables---")
    for insert_name, insert_description in inserts.items():
        execute_statement(connect, f"Inserindo valores em {insert_name}", insert_description)

# -----------------------------------------------------------------------------
# Função Conteudo IA
# -----------------------------------------------------------------------------

def gerar_conteudo_ia(connect):
    print("\n--- GERADOR DE CONTEÚDO COM IA (GEMINI) ---")
    cursor = connect.cursor()
    
    try:
        cursor.execute("SELECT id_topico, titulo FROM TOPICO ORDER BY id_topico")
        topicos = cursor.fetchall()
        if not topicos:
            print("Nenhum tópico encontrado. Cadastre um tópico primeiro.")
            return
            
        print("\nTópicos disponíveis:")
        for t in topicos:
            print(f"{t[0]} - {t[1]}")
            
        try:
            id_topico = int(input("\nDigite o ID do tópico que deseja estudar: "))
        except ValueError:
            print("ID inválido.")
            return
            
        titulo_topico = next((t[1] for t in topicos if t[0] == id_topico), None)
        if not titulo_topico:
            print("Tópico não encontrado.")
            return

        print("\nO que você deseja que a IA gere?")
        print("1. Resumo")
        print("2. Flashcards")
        print("3. Plano de Estudo")
        opcao_tipo = input("Escolha a opção (1-3): ")
        
        mapa_tipos = {'1': 'Resumo', '2': 'Flashcards', '3': 'Plano de Estudo'}
        tipo = mapa_tipos.get(opcao_tipo)
        if not tipo:
            print("Opção inválida.")
            return

        prompt_base = f"Crie um {tipo} sobre o tema '{titulo_topico}'."
        if tipo == 'Flashcards':
             prompt_base += " Formate a saída como 'Pergunta: ... Resposta: ...' para cada flashcard."
             
        prompt_usuario = input(f"\nPrompt base: '{prompt_base}'\nDeseja adicionar alguma instrução extra? (Deixe em branco para usar o padrão): ")
        
        prompt_final = prompt_base if prompt_usuario.strip() == "" else f"{prompt_base} Instrução extra: {prompt_usuario}"

        print("\nConsultando a IA... Aguarde um momento.")
        model = genai.GenerativeModel('gemini-2.5-flash')
        response = model.generate_content(prompt_final)
        resultado_ia = response.text

        print("\n================ RESULTADO GERADO PELA IA ================\n")
        print(resultado_ia)
        print("\n==========================================================\n")

        salvar = input("Deseja salvar este conteúdo no banco de dados? (S/N): ").strip().upper()
        if salvar == 'S':
            cursor.execute("SELECT COALESCE(MAX(id_conteudo), 0) + 1 FROM CONTEUDO_IA")
            novo_id = cursor.fetchone()[0]
            
            query_insert = """
            INSERT INTO CONTEUDO_IA (id_conteudo, id_topico, tipo, prompt, resultado)
            VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(query_insert, (novo_id, id_topico, tipo, prompt_final, resultado_ia))
            connect.commit()
            print(f"\nConteúdo salvo na tabela CONTEUDO_IA (ID do Conteúdo: {novo_id}).")
        else:
            print("Conteúdo descartado.")

    except Exception as e:
        connect.rollback()
        print(f"\nErro durante a geração ou salvamento: {e}")
    finally:
        cursor.close()


# -----------------------------------------------------------------------------
# Operações Interativas (CRUD) por Tabela
# -----------------------------------------------------------------------------

def insert(connect):
    print("\n--- INSERÇÃO DE DADOS ---")
    available_tables = print_tabelas_disponiveis()
    tabela = select_table_by_input(available_tables)
    
    if not tabela: return

    colunas = table_columns[tabela]
    fk_info = get_foreign_keys_info().get(tabela, [])
    
    print(f"\nInserindo em {tabela}. \nColunas necessárias: {', '.join(colunas)}")
    if fk_info:
        print(f"ATENÇÃO! Esta tabela requer IDs existentes nas seguintes tabelas pai: {', '.join(fk_info)}")

    valores = []
    for col in colunas:
        val = input(f"Digite o valor para '{col}' (deixe vazio para NULL): ")
        if val.strip() == "":
            valores.append(None)
        else:
            valores.append(val)

    placeholders = ", ".join(["%s"] * len(colunas))
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        sql.Identifier(tabela.lower()),
        sql.SQL(", ").join(map(sql.Identifier, colunas)),
        sql.SQL(placeholders)
    )

    cursor = connect.cursor()
    try:
        cursor.execute(query, valores)
        connect.commit()
        print(f"Registro inserido com sucesso em {tabela}!")
    except psycopg2.Error as e:
        connect.rollback()
        print(f"\nErro ao inserir: Ocorreu uma violação de integridade ou tipo incorreto.")
        print(f"Detalhe do erro: {e.pgerror if hasattr(e, 'pgerror') else e}")
    finally:
        cursor.close()


def update(connect):
    print("\n--- ATUALIZAÇÃO DE DADOS ---")
    available_tables = print_tabelas_disponiveis()
    tabela = select_table_by_input(available_tables)
    
    if not tabela: return

    colunas = table_columns[tabela]
    pk_col = colunas[0]
    
    cursor = connect.cursor()
    try:
        cursor.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier(tabela.lower())))
        print_result(cursor)
    except Exception as e:
         print(f"Erro ao ler tabela: {e}")
         return

    pk_val = input(f"\nDigite o valor da chave primária ({pk_col}) do registro a ser atualizado: ")
    col_update = input(f"Digite a coluna que deseja atualizar (Opções: {', '.join(colunas)}): ").lower()
    
    if col_update not in [c.lower() for c in colunas]:
        print("Coluna inválida.")
        return
        
    novo_val = input(f"Digite o novo valor para '{col_update}' (deixe vazio para NULL): ")
    if novo_val.strip() == "": novo_val = None

    query = sql.SQL("UPDATE {} SET {} = %s WHERE {} = %s").format(
        sql.Identifier(tabela.lower()),
        sql.Identifier(col_update),
        sql.Identifier(pk_col)
    )

    try:
        cursor.execute(query, (novo_val, pk_val))
        if cursor.rowcount == 0:
            print("Nenhum registro encontrado com esse ID.")
        else:
            connect.commit()
            print(f"Registro atualizado com sucesso em {tabela}!")
    except psycopg2.Error as e:
        connect.rollback()
        print(f"Erro ao atualizar: {e.pgerror if hasattr(e, 'pgerror') else e}")
    finally:
        cursor.close()


def delete(connect):
    print("\n--- EXCLUSÃO DE DADOS ---")
    available_tables = print_tabelas_disponiveis()
    tabela = select_table_by_input(available_tables)
    
    if not tabela: return

    colunas = table_columns[tabela]
    pk_col = colunas[0]
    
    cursor = connect.cursor()
    try:
         cursor.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier(tabela.lower())))
         print_result(cursor)
    except Exception as e:
         pass

    pk_val = input(f"\nDigite o valor da chave primária ({pk_col}) do registro a ser deletado: ")
    
    confirm = input(f"TEM CERTEZA que deseja deletar o registro com {pk_col}={pk_val} da tabela {tabela}? (S/N): ")
    if confirm.upper() != 'S':
        print("Operação cancelada.")
        return

    query = sql.SQL("DELETE FROM {} WHERE {} = %s").format(
        sql.Identifier(tabela.lower()),
        sql.Identifier(pk_col)
    )

    try:
        cursor.execute(query, (pk_val,))
        if cursor.rowcount == 0:
            print("Nenhum registro encontrado com esse ID.")
        else:
            connect.commit()
            print(f"Registro deletado com sucesso de {tabela}!")
    except psycopg2.Error as e:
        connect.rollback()
        print(f"\nErro ao deletar: Este registro provavelmene está sendo usado como chave estrangeira em outra tabela.")
        print(f"Detalhe: {e.pgerror if hasattr(e, 'pgerror') else e}")
    finally:
        cursor.close()


def show_table(connect):
    print("\n---SELECIONAR TABELA---")
    for table_name in tables:
        print(f"Nome: {table_name}")

    name = input("\nDigite o nome da tabela que deseja consultar: ").upper().strip()
    if name not in tables:
        print("Tabela inválida.")
        return

    cursor = connect.cursor()
    try:
        query = sql.SQL("SELECT * FROM {} ORDER BY 1").format(sql.Identifier(name.lower()))
        cursor.execute(query)
    except psycopg2.Error as e:
        print(e)
    else:
        print(f"\nTABELA {name}")
        print_result(cursor)
    finally:
        cursor.close()


# -----------------------------------------------------------------------------
# Consultas solicitadas
# -----------------------------------------------------------------------------
def consulta1(connect):
    select_query = """
    SELECT
        disc.nome AS disciplina,
        COUNT(sess.id_sessao) AS total_sessoes_concluidas,
        SUM(sess.tempo_min) AS tempo_total_minutos
    FROM DISCIPLINA AS disc
    INNER JOIN TOPICO AS topi
        ON disc.id_disciplina = topi.id_disciplina
    INNER JOIN SESSAO_ESTUDO AS sess
        ON topi.id_topico = sess.id_topico
    WHERE sess.status = 'Concluída'
    GROUP BY disc.nome
    ORDER BY tempo_total_minutos DESC
    """
    print("\nPrimeira Consulta: tempo total de estudo por disciplina, considerando apenas sessões concluídas.")
    cursor = connect.cursor()
    cursor.execute(select_query)
    
    print_tabular_e_grafico(
        cursor=cursor, 
        titulo_grafico="Tempo Total de Estudo por Disciplina", 
        coluna_x="disciplina", 
        coluna_y="tempo_total_minutos", 
        tipo='bar'
    )
    cursor.close()


def consulta2(connect):
    select_query = """
    SELECT
        met.nome AS metodo_estudo,
        COUNT(des.id_desempenho) AS total_avaliacoes,
        ROUND(AVG(des.nota), 2) AS media_nota,
        SUM(des.acertos) AS total_acertos,
        SUM(des.erros) AS total_erros
    FROM METODO_ESTUDO AS met
    INNER JOIN SESSAO_ESTUDO AS sess
        ON met.id_metodo = sess.id_metodo
    INNER JOIN DESEMPENHO AS des
        ON sess.id_sessao = des.id_sessao
    GROUP BY met.nome
    ORDER BY media_nota DESC
    """
    print("\nSegunda Consulta: desempenho médio por método de estudo.")
    cursor = connect.cursor()
    cursor.execute(select_query)
    
    print_tabular_e_grafico(
        cursor=cursor, 
        titulo_grafico="Desempenho Médio por Método de Estudo", 
        coluna_x="metodo_estudo", 
        coluna_y="media_nota", 
        tipo='bar'
    )
    cursor.close()


def consulta3(connect):
    select_query = """
    SELECT
        disc.nome AS disciplina,
        COUNT(flash.id_flashcard) AS total_flashcards
    FROM DISCIPLINA AS disc
    INNER JOIN TOPICO AS topi
        ON disc.id_disciplina = topi.id_disciplina
    INNER JOIN FLASHCARD AS flash
        ON topi.id_topico = flash.id_topico
    GROUP BY disc.nome
    ORDER BY total_flashcards DESC
    """
    print("\nTerceira Consulta: quantidade de flashcards por disciplina.")
    cursor = connect.cursor()
    cursor.execute(select_query)
    
    print_tabular_e_grafico(
        cursor=cursor, 
        titulo_grafico="Proporção de Flashcards por Disciplina", 
        coluna_x="disciplina", 
        coluna_y="total_flashcards", 
        tipo='pie'
    )
    cursor.close()

def exit_db(connect):
    print("\n---EXIT DB---")
    if connect is not None and connect.closed == 0:
        connect.close()
    print("Conexão com o banco de dados foi encerrada!")


# -----------------------------------------------------------------------------
# Menu principal
# -----------------------------------------------------------------------------
def menu(connect):
    while True:
        interface = """
       =========================================
                  SISTEMA CHRONOHELP
       =========================================
       
       [ OPERAÇÕES DE TABELA ]
        1. Consultar dados de uma Tabela (SELECT)
        2. Inserir dados em uma Tabela (INSERT)
        3. Atualizar dados de uma Tabela (UPDATE)
        4. Excluir dados de uma Tabela (DELETE)
       
       [ RELATÓRIOS E GRÁFICOS ANALÍTICOS ]
        5. CONSULTA 01 - Tempo total por disciplina
        6. CONSULTA 02 - Desempenho médio por método
        7. CONSULTA 03 - Flashcards por disciplina

       [ INTELIGÊNCIA ARTIFICIAL ]
        8. Gerar Conteúdo com IA

       [ ADMINISTRAÇÃO ]
        9. CREATE Todas as Tabelas (Cria Tabelas)
        10. TRUNCATE Todas as Tabelas (Limpa Dados)
        11. DROP Todas as Tabelas (Destrói DB)
        12. INSERT Todos os Dados (Popula DB)
       
        0. DISCONNECT DB E SAIR
       =========================================
        """
        print(interface)

        try:
            choice = int(input("Opção: "))
        except ValueError:
            print("Opção inválida. Digite um número.")
            continue

        if choice == 0:
            exit_db(connect)
            print("Programa encerrado.")
            break
        elif choice == 1:
            show_table(connect)
        elif choice == 2:
            insert(connect)
        elif choice == 3:
            update(connect)
        elif choice == 4:
            delete(connect)
        elif choice == 5:
            consulta1(connect)
        elif choice == 6:
            consulta2(connect)
        elif choice == 7:
            consulta3(connect)
        elif choice == 8:
            gerar_conteudo_ia(connect)  
        elif choice == 9:
            create_all_tables(connect)
        elif choice == 10:
            truncate_all_tables(connect)
        elif choice == 11:
            drop_all_tables(connect)
        elif choice == 12:
            populate_all_tables(connect)
        else:
            print("Erro. Tente novamente com uma opção válida.")


if __name__ == "__main__":
    con = connect_chronohelp()
    if con is not None:
        try:
            menu(con)
        except KeyboardInterrupt:
            print("\nInterrupção solicitada pelo usuário.")
            exit_db(con)
        except Exception as e:
            print("Erro durante a execução do programa:", e)
            exit_db(con)