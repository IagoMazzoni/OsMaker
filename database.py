import sqlite3

def conectar():
    conn = sqlite3.connect("os_database.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ordens_servico (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente TEXT NOT NULL,
            descricao TEXT NOT NULL,
            valor REAL NOT NULL,
            data TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn

def listar_os(filtro=None):
    conn = conectar()
    cursor = conn.cursor()
    if filtro:
        cursor.execute("SELECT * FROM ordens_servico WHERE cliente LIKE ?", (f"%{filtro}%",))
    else:
        cursor.execute("SELECT * FROM ordens_servico")
    return cursor.fetchall()

def adicionar_os(cliente, descricao, valor, data):
    conn = conectar()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO ordens_servico (cliente, descricao, valor, data) VALUES (?, ?, ?, ?)",
                   (cliente, descricao, valor, data))
    conn.commit()

def atualizar_os(id_os, descricao, valor):
    conn = conectar()
    cursor = conn.cursor()
    cursor.execute("UPDATE ordens_servico SET descricao=?, valor=? WHERE id=?",
                   (descricao, valor, id_os))
    conn.commit()

def excluir_os(id_os):
    conn = conectar()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM ordens_servico WHERE id=?", (id_os,))
    conn.commit()
