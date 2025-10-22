import tkinter as tk
from tkinter import messagebox, ttk
from database import conectar
from pdf_generator import gerar_pdf

conn = conectar()
cursor = conn.cursor()

def atualizar_lista():
    for item in tree.get_children():
        tree.delete(item)

    cursor.execute("SELECT * FROM ordens_servico")
    for row in cursor.fetchall():
        tree.insert("", "end", values=row)

def adicionar_os():
    cliente = entry_cliente.get()
    descricao = entry_descricao.get()
    valor = entry_valor.get()
    data = entry_data.get()

    if not cliente or not descricao or not valor or not data:
        messagebox.showwarning("Aviso", "Preencha todos os campos!")
        return

    cursor.execute("INSERT INTO ordens_servico (cliente, descricao, valor, data) VALUES (?, ?, ?, ?)",
                   (cliente, descricao, valor, data))
    conn.commit()
    atualizar_lista()
    limpar_campos()
    messagebox.showinfo("Sucesso", "Ordem de serviço adicionada!")

def editar_os():
    selecionado = tree.focus()
    if not selecionado:
        messagebox.showwarning("Aviso", "Selecione uma OS para editar!")
        return

    valores = tree.item(selecionado, "values")
    nova_descricao = entry_descricao.get()
    novo_valor = entry_valor.get()

    cursor.execute("UPDATE ordens_servico SET descricao=?, valor=? WHERE id=?",
                   (nova_descricao, novo_valor, valores[0]))
    conn.commit()
    atualizar_lista()
    messagebox.showinfo("Sucesso", "Ordem de serviço atualizada!")

def excluir_os():
    selecionado = tree.focus()
    if not selecionado:
        messagebox.showwarning("Aviso", "Selecione uma OS para excluir!")
        return

    valores = tree.item(selecionado, "values")
    cursor.execute("DELETE FROM ordens_servico WHERE id=?", (valores[0],))
    conn.commit()
    atualizar_lista()
    messagebox.showinfo("Sucesso", "Ordem de serviço excluída!")

def gerar_pdf_os():
    selecionado = tree.focus()
    if not selecionado:
        messagebox.showwarning("Aviso", "Selecione uma OS para gerar o PDF!")
        return

    valores = tree.item(selecionado, "values")
    ordem = {
        "id": int(valores[0]),
        "cliente": valores[1],
        "descricao": valores[2],
        "valor": float(valores[3]),
        "data": valores[4]
    }
    arquivo = gerar_pdf(ordem)
    messagebox.showinfo("PDF Gerado", f"Arquivo salvo como: {arquivo}")

def limpar_campos():
    entry_cliente.delete(0, tk.END)
    entry_descricao.delete(0, tk.END)
    entry_valor.delete(0, tk.END)
    entry_data.delete(0, tk.END)

# ---------- Interface ----------
janela = tk.Tk()
janela.title("Sistema de Ordens de Serviço")
janela.geometry("800x500")

# Campos de entrada
tk.Label(janela, text="Cliente:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
entry_cliente = tk.Entry(janela, width=30)
entry_cliente.grid(row=0, column=1)

tk.Label(janela, text="Descrição:").grid(row=1, column=0, padx=5, pady=5, sticky="e")
entry_descricao = tk.Entry(janela, width=30)
entry_descricao.grid(row=1, column=1)

tk.Label(janela, text="Valor (R$):").grid(row=2, column=0, padx=5, pady=5, sticky="e")
entry_valor = tk.Entry(janela, width=30)
entry_valor.grid(row=2, column=1)

tk.Label(janela, text="Data:").grid(row=3, column=0, padx=5, pady=5, sticky="e")
entry_data = tk.Entry(janela, width=30)
entry_data.grid(row=3, column=1)

# Botões
tk.Button(janela, text="Adicionar", command=adicionar_os, width=15).grid(row=0, column=2, padx=10)
tk.Button(janela, text="Editar", command=editar_os, width=15).grid(row=1, column=2)
tk.Button(janela, text="Excluir", command=excluir_os, width=15).grid(row=2, column=2)
tk.Button(janela, text="Gerar PDF", command=gerar_pdf_os, width=15).grid(row=3, column=2)

# Tabela
tree = ttk.Treeview(janela, columns=("ID", "Cliente", "Descrição", "Valor", "Data"), show="headings")
tree.heading("ID", text="ID")
tree.heading("Cliente", text="Cliente")
tree.heading("Descrição", text="Descrição")
tree.heading("Valor", text="Valor (R$)")
tree.heading("Data", text="Data")
tree.grid(row=5, column=0, columnspan=3, padx=10, pady=10, sticky="nsew")

# Scrollbar
scroll = ttk.Scrollbar(janela, orient="vertical", command=tree.yview)
tree.configure(yscroll=scroll.set)
scroll.grid(row=5, column=3, sticky="ns")

janela.grid_rowconfigure(5, weight=1)
janela.grid_columnconfigure(1, weight=1)

atualizar_lista()
janela.mainloop()
