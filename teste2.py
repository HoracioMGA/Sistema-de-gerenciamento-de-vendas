import getpass
from datetime import date
from decimal import Decimal, InvalidOperation

try:
    import mysql.connector
except ImportError:
    print("Driver do MySQL nao encontrado. Instale com:")
    print("python -m pip install mysql-connector-python")
    raise SystemExit

HOST = "localhost"
USUARIO = "root"
BANCO = "sistema_vendas"
FORMAS_PAGAMENTO = ("pix", "dinheiro", "debito", "credito")

conexao = None

TABELAS = [
    """CREATE TABLE IF NOT EXISTS categorias (
           id_categoria INT NOT NULL AUTO_INCREMENT,
           nome VARCHAR(50) NOT NULL,
           PRIMARY KEY (id_categoria),
           UNIQUE (nome)
       )""",
    """CREATE TABLE IF NOT EXISTS produtos (
           id_produto INT NOT NULL AUTO_INCREMENT,
           nome VARCHAR(100)  NOT NULL,
           preco DECIMAL(10,2) NOT NULL,
           id_categoria INT NOT NULL,
           PRIMARY KEY (id_produto),
           UNIQUE (nome),
           FOREIGN KEY (id_categoria) REFERENCES categorias (id_categoria)
       )""",
    """CREATE TABLE IF NOT EXISTS vendas (
           id_venda INT NOT NULL AUTO_INCREMENT,
           id_produto INT NOT NULL,
           quantidade INT NOT NULL DEFAULT 1,
           preco_unitario  DECIMAL(10,2) NOT NULL,
           forma_pagamento ENUM('pix', 'dinheiro', 'debito', 'credito') NOT NULL DEFAULT 'dinheiro',
           data_venda DATE NOT NULL,
           PRIMARY KEY (id_venda),
           FOREIGN KEY (id_produto) REFERENCES produtos (id_produto)
       )""",
]

VIEWS = [
    """CREATE OR REPLACE VIEW vw_vendas_detalhe AS
       SELECT v.id_venda, v.data_venda, p.nome AS produto, c.nome AS categoria,
              v.quantidade, v.preco_unitario,
              v.quantidade * v.preco_unitario AS total, v.forma_pagamento
         FROM vendas v
         INNER JOIN produtos   p ON p.id_produto   = v.id_produto
         INNER JOIN categorias c ON c.id_categoria = p.id_categoria""",
    """CREATE OR REPLACE VIEW vw_faturamento_categoria AS
       SELECT c.nome AS categoria, COUNT(v.id_venda) AS qtd_vendas,
              SUM(v.quantidade) AS unidades_vendidas,
              SUM(v.quantidade * v.preco_unitario) AS faturamento
         FROM categorias c
         INNER JOIN produtos p ON p.id_categoria = c.id_categoria
         INNER JOIN vendas   v ON v.id_produto   = p.id_produto
        GROUP BY c.id_categoria, c.nome""",
    """CREATE OR REPLACE VIEW vw_faturamento_pagamento AS
       SELECT forma_pagamento, COUNT(*) AS qtd_vendas,
              SUM(quantidade * preco_unitario) AS faturamento
         FROM vendas
        GROUP BY forma_pagamento""",
]

def executar(sql, valores=()):
    cursor = conexao.cursor()
    cursor.execute(sql, valores)
    resultado = (cursor.lastrowid, cursor.rowcount)
    cursor.close()
    return resultado

def consultar(sql, valores=()):
    cursor = conexao.cursor()
    cursor.execute(sql, valores)
    linhas = cursor.fetchall()
    cursor.close()
    return linhas

def popular_exemplo():
    if consultar("SELECT COUNT(*) FROM categorias")[0][0] > 0:
        return

    cursor = conexao.cursor()
    cursor.executemany(
        "INSERT INTO categorias (nome) VALUES (%s)",
        [("Comida",), ("Bebidas",), ("Acessorios",), ("Eletronicos",), ("Casa",)],
    )
    cursor.executemany(
        "INSERT INTO produtos (nome, preco, id_categoria) VALUES (%s, %s, %s)",
        [("Arroz", "2.50", 1), ("Feijão", "18.90", 1),
         ("Whisky", "59.99", 2), ("Cachaça", "89.00", 2),
         ("Colar de prata", "749.90", 3), ("Brinco", "45.50", 3),
         ("Fone de Ouvido", "119.90", 4), ("Carregador", "99.00", 4),
         ("Sofá", "320.00", 5), ("TV LCD", "1127.90", 5)],
    )
    cursor.executemany(
        """INSERT INTO vendas (id_produto, quantidade, preco_unitario, forma_pagamento, data_venda)
           VALUES (%s, %s, %s, %s, %s)""",
        [(1, 10, "2.50", "dinheiro", "2026-09-03"), (3, 1, "59.99", "pix", "2026-09-10"),
         (2, 3, "18.90", "debito", "2026-09-18"), (4, 1, "89.00", "credito", "2026-10-02"),
         (3, 2, "59.99", "pix", "2026-10-09"), (5, 1, "1127.90", "credito", "2026-10-15"),
         (7, 1, "119.90", "debito", "2026-10-28"), (6, 2, "45.50", "pix", "2026-11-05"),
         (8, 3, "99.00", "credito", "2026-11-12"), (1, 20, "2.50", "dinheiro", "2026-11-20")],
    )
    cursor.close()
    print("Banco novo: dados de exemplo foram criados.")

def conectar_banco():
    global conexao
    senha = getpass.getpass("Senha do MySQL (usuario %s): " % USUARIO)
    try:
        conexao = mysql.connector.connect(host=HOST, user=USUARIO, password=senha)
        conexao.autocommit = True
        cursor = conexao.cursor()
        cursor.execute("CREATE DATABASE IF NOT EXISTS " + BANCO)
        cursor.execute("USE " + BANCO)
        cursor.close()
        for comando in TABELAS:
            executar(comando)
        for comando in VIEWS:
            executar(comando)
        popular_exemplo()
        return True
    except mysql.connector.Error as erro:
        print("\nNao foi possivel conectar ao MySQL:", erro)
        print("Confira: servidor ligado, usuario/senha corretos.")
        return False

def moeda(valor):
    texto = "{:,.2f}".format(valor)
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + texto

def ler_texto(mensagem):
    while True:
        valor = input(mensagem).strip()
        if valor == "":
            print("  ! O campo nao pode ficar vazio.")
        elif len(valor) > 100:
            print("  ! Maximo de 100 caracteres.")
        else:
            return valor

def ler_inteiro_positivo(mensagem):
    while True:
        try:
            numero = int(input(mensagem))
        except ValueError:
            print("  ! Digite um numero inteiro.")
            continue
        if numero <= 0:
            print("  ! O valor deve ser maior que zero.")
        elif numero > 2000000000:
            print("  ! Numero grande demais.")
        else:
            return numero

def ler_preco(mensagem):
    while True:
        texto = input(mensagem).strip().replace(",", ".")
        try:
            valor = Decimal(texto)
        except InvalidOperation:
            print("  ! Valor invalido. Exemplo: 19,90")
            continue
        if not valor.is_finite():
            print("  ! Valor invalido. Exemplo: 19,90")
        elif valor < 0:
            print("  ! O preco nao pode ser negativo.")
        elif valor > Decimal("99999999.99"):
            print("  ! Valor acima do limite.")
        else:
            return valor.quantize(Decimal("0.01"))

def ler_pagamento(mensagem):
    while True:
        valor = input(mensagem).strip().lower()
        if valor in FORMAS_PAGAMENTO:
            return valor
        print("Opcao invalida.")

def confirmar(mensagem):
    return input(mensagem + " (s/n): ").strip().lower() in ("s", "sim")

def obter_id_produto(nome, preco):
    linhas = consultar("SELECT id_produto FROM produtos WHERE nome = %s", (nome,))
    if len(linhas) > 0:
        return linhas[0][0]

    print("Produto novo. Escolha a categoria dele:")
    categorias = consultar("SELECT id_categoria, nome FROM categorias ORDER BY id_categoria")
    ids_validos = []
    for id_categoria, nome_categoria in categorias:
        print("  ", id_categoria, "-", nome_categoria)
        ids_validos.append(id_categoria)
    while True:
        escolhida = ler_inteiro_positivo("Numero da categoria: ")
        if escolhida in ids_validos:
            break
        print("  ! Categoria invalida.")

    novo_id, _ = executar(
        "INSERT INTO produtos (nome, preco, id_categoria) VALUES (%s, %s, %s)",
        (nome, preco, escolhida),
    )
    return novo_id

def cadastrar_venda():
    print("CADASTRAR VENDA \n")
    produto = ler_texto("Nome do produto: ")
    quantidade = ler_inteiro_positivo("Quantidade: ")
    preco = ler_preco("Preco unitario: ")
    pagamento = ler_pagamento("Metodo de pagamento (pix, dinheiro, debito, credito): ")

    id_produto = obter_id_produto(produto, preco)
    total = quantidade * preco

    id_venda, _ = executar(
        """INSERT INTO vendas (id_produto, quantidade, preco_unitario, forma_pagamento, data_venda)
           VALUES (%s, %s, %s, %s, %s)""",
        (id_produto, quantidade, preco, pagamento, date.today().isoformat()),
    )
    print("Venda cadastrada com sucesso! ID:", id_venda, "| Total:", moeda(total))

def listar_vendas():
    print("LISTA DE VENDAS \n")
    linhas = consultar(
        """SELECT v.id_venda, p.nome, v.quantidade, v.preco_unitario, v.forma_pagamento, v.data_venda
             FROM vendas v
             INNER JOIN produtos p ON p.id_produto = v.id_produto
            ORDER BY v.id_venda"""
    )
    if len(linhas) == 0:
        print("Nenhuma venda cadastrada.")
        return

    soma_geral = Decimal("0.00")
    for id_venda, produto, quantidade, preco, pagamento, data in linhas:
        preco = Decimal(str(preco))
        total = quantidade * preco
        print(
            "ID:", id_venda,
            "| Data:", data,
            "| Produto:", produto,
            "| Qtd:", quantidade,
            "| Preco:", moeda(preco),
            "| Total:", moeda(total),
            "| Pagamento:", pagamento
        )
        soma_geral = soma_geral + total

    print("Total geral das vendas:", moeda(soma_geral))

def atualizar_venda():
    print("ATUALIZAR VENDA \n")
    id_procurado = ler_inteiro_positivo("Digite o ID da venda para atualizar: ")

    existe = consultar("SELECT id_venda FROM vendas WHERE id_venda = %s", (id_procurado,))
    if len(existe) == 0:
        print("Venda nao encontrada.")
        return

    produto = ler_texto("Novo nome do produto: ")
    quantidade = ler_inteiro_positivo("Nova quantidade: ")
    pagamento = ler_pagamento("Novo metodo de pagamento (pix, dinheiro, debito, credito): ")
    preco = ler_preco("Novo preco unitario: ")

    id_produto = obter_id_produto(produto, preco)
    executar(
        """UPDATE vendas
              SET id_produto = %s, quantidade = %s, forma_pagamento = %s, preco_unitario = %s
            WHERE id_venda = %s""",
        (id_produto, quantidade, pagamento, preco, id_procurado),
    )
    print("Venda atualizada! Novo total:", moeda(quantidade * preco))

def excluir_venda():
    print("EXCLUIR VENDA \n")
    id_procurado = ler_inteiro_positivo("Digite o ID da venda para excluir: ")

    linhas = consultar(
        """SELECT p.nome, v.quantidade, v.preco_unitario
             FROM vendas v INNER JOIN produtos p ON p.id_produto = v.id_produto
            WHERE v.id_venda = %s""",
        (id_procurado,),
    )
    if len(linhas) == 0:
        print("Venda nao encontrada.")
        return

    produto, quantidade, preco = linhas[0]
    print("Venda:", produto, "| Qtd:", quantidade, "| Preco:", moeda(Decimal(str(preco))))
    if confirmar("Tem certeza que deseja excluir?"):
        executar("DELETE FROM vendas WHERE id_venda = %s", (id_procurado,))
        print("Venda excluida!")
    else:
        print("Exclusao cancelada.")

def relatorios():
    print("RELATORIOS (views do banco) \n")

    print("Faturamento por categoria:")
    for categoria, qtd, unidades, faturamento in consultar(
        "SELECT categoria, qtd_vendas, unidades_vendidas, faturamento "
        "FROM vw_faturamento_categoria ORDER BY faturamento DESC"
    ):
        print("  ", categoria, "| Vendas:", qtd, "| Unidades:", unidades,
              "| Faturamento:", moeda(Decimal(str(faturamento))))

    print("\nFaturamento por forma de pagamento:")
    for pagamento, qtd, faturamento in consultar(
        "SELECT forma_pagamento, qtd_vendas, faturamento "
        "FROM vw_faturamento_pagamento ORDER BY faturamento DESC"
    ):
        print("  ", pagamento, "| Vendas:", qtd,
              "| Faturamento:", moeda(Decimal(str(faturamento))))

def main():
    if not conectar_banco():
        return

    try:
        while True:
            print("\n1 - Cadastrar")
            print("2 - Listar")
            print("3 - Atualizar")
            print("4 - Excluir")
            print("5 - Relatorios")
            print("0 - Sair")

            opcao = input("Escolha uma opcao: ")

            try:
                if opcao == "1":
                    cadastrar_venda()
                elif opcao == "2":
                    listar_vendas()
                elif opcao == "3":
                    atualizar_venda()
                elif opcao == "4":
                    excluir_venda()
                elif opcao == "5":
                    relatorios()
                elif opcao == "0":
                    print("Saindo...")
                    break
                else:
                    print("Opcao invalida.")
            except mysql.connector.Error as erro:
                print("\n! Erro no banco de dados:", erro)
    except (KeyboardInterrupt, EOFError):
        print("\nEncerrado pelo usuario.")
    finally:
        conexao.close()

main()
