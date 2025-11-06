#!/usr/bin/env python3
# ordem_servico_pyqt.py
"""
Ordem de Serviço - versão ajustada com layout solicitado (cliente, veículo,
tabelas lado a lado para serviços e produtos, totais e PDF).
"""

import sys
import sqlite3
import json
import unicodedata
import re
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle
from PyQt5 import QtWidgets, QtCore, QtGui
import os
from pathlib import Path
import tempfile
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtWidgets import QDialog, QVBoxLayout, QPushButton, QHBoxLayout, QMessageBox
from PyQt5.QtCore import QUrl
from pathlib import Path
import shutil
import time

DB_FILENAME = "os_sqlite.db"

# ---------------- Database utilities and migration ----------------

def conectar():
    conn = sqlite3.connect(DB_FILENAME)
    conn.row_factory = sqlite3.Row
    _migrar_schema(conn)
    return conn

def _migrar_schema(conn):
    """
    Garante que a tabela ordens_servico contenha colunas necessárias.
    Se a tabela não existir, cria com o schema completo.
    Se existir, adiciona colunas faltantes.
    """
    cursor = conn.cursor()
    # criar tabela se não existir (schema completo)
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS ordens_servico (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            os_num TEXT,
            cliente TEXT,
            rg TEXT,
            cnpj TEXT,
            tel TEXT,
            cel TEXT,
            nasc TEXT,
            endereco TEXT,
            cidade TEXT,
            uf TEXT,
            cep TEXT,
            marca TEXT,
            placa TEXT,
            tipo TEXT,
            modelo TEXT,
            servicos_json TEXT,
            produtos_json TEXT,
            total_servicos REAL DEFAULT 0,
            total_pecas REAL DEFAULT 0,
            total_geral REAL DEFAULT 0,
            data TEXT,
            status TEXT DEFAULT 'Aberta',
            descricao TEXT,
            valor REAL DEFAULT 0
        )
        """
    )
    conn.commit()

    # (Se for necessário adicionar colunas futuras, poderia-se checar PRAGMA table_info e ALTER TABLE)
    # Por simplicidade só garantimos criação da tabela acima.

def inserir_os(conn, ordem: dict):
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO ordens_servico (
            os_num, cliente, rg, cnpj, tel, cel, nasc, endereco, cidade, uf, cep,
            marca, placa, tipo, modelo,
            servicos_json, produtos_json,
            total_servicos, total_pecas, total_geral,
            data, status, descricao, valor
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ordem.get("os_num"),
            ordem.get("cliente"),
            ordem.get("rg"),
            ordem.get("cnpj"),
            ordem.get("tel"),
            ordem.get("cel"),
            ordem.get("nasc"),
            ordem.get("endereco"),
            ordem.get("cidade"),
            ordem.get("uf"),
            ordem.get("cep"),
            ordem.get("marca"),
            ordem.get("placa"),
            ordem.get("tipo"),
            ordem.get("modelo"),
            json.dumps(ordem.get("servicos", []), ensure_ascii=False),
            json.dumps(ordem.get("produtos", []), ensure_ascii=False),
            ordem.get("total_servicos", 0),
            ordem.get("total_pecas", 0),
            ordem.get("total_geral", 0),
            ordem.get("data"),
            ordem.get("status"),
            ordem.get("descricao"),
            ordem.get("valor", 0)
        ),
    )
    conn.commit()
    return cursor.lastrowid

def atualizar_os(conn, os_id, ordem: dict):
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE ordens_servico SET
            os_num=?, cliente=?, rg=?, cnpj=?, tel=?, cel=?, nasc=?, endereco=?, cidade=?, uf=?, cep=?,
            marca=?, placa=?, tipo=?, modelo=?,
            servicos_json=?, produtos_json=?,
            total_servicos=?, total_pecas=?, total_geral=?,
            data=?, status=?, descricao=?, valor=?
        WHERE id=?
        """,
        (
            ordem.get("os_num"),
            ordem.get("cliente"),
            ordem.get("rg"),
            ordem.get("cnpj"),
            ordem.get("tel"),
            ordem.get("cel"),
            ordem.get("nasc"),
            ordem.get("endereco"),
            ordem.get("cidade"),
            ordem.get("uf"),
            ordem.get("cep"),
            ordem.get("marca"),
            ordem.get("placa"),
            ordem.get("tipo"),
            ordem.get("modelo"),
            json.dumps(ordem.get("servicos", []), ensure_ascii=False),
            json.dumps(ordem.get("produtos", []), ensure_ascii=False),
            ordem.get("total_servicos", 0),
            ordem.get("total_pecas", 0),
            ordem.get("total_geral", 0),
            ordem.get("data"),
            ordem.get("status"),
            ordem.get("descricao"),
            ordem.get("valor", 0),
            os_id
        ),
    )
    conn.commit()

def excluir_os_db(conn, os_id):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM ordens_servico WHERE id=?", (os_id,))
    conn.commit()

def listar_todos(conn, filtro_cliente=None, data_inicio=None, data_fim=None):
    cursor = conn.cursor()
    query = "SELECT * FROM ordens_servico"
    clauses = []
    params = []
    if filtro_cliente:
        clauses.append("cliente LIKE ?")
        params.append(f"%{filtro_cliente}%")
    if data_inicio:
        clauses.append("date(data) >= date(?)")
        params.append(data_inicio)
    if data_fim:
        clauses.append("date(data) <= date(?)")
        params.append(data_fim)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY date(data) DESC"
    cursor.execute(query, params)
    return cursor.fetchall()

# ---------------- PDF generator (novo layout) ----------------

def _limpar_nome_arquivo(text):
    # remove acentuação e caracteres indesejados
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    only_ascii = nfkd.encode("ASCII", "ignore").decode()
    cleaned = re.sub(r"[^A-Za-z0-9_\-]", "_", only_ascii)
    return cleaned




class PDFPreviewDialog(QDialog):
    def __init__(self, pdf_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pré-visualização da Ordem de Serviço")
        self.resize(800, 600)
        self.pdf_path = pdf_path

        layout = QVBoxLayout(self)

        # Visualizador de PDF (usa o motor do navegador)
        self.viewer = QWebEngineView()
        self.viewer.load(QUrl.fromLocalFile(os.path.abspath(pdf_path)))
        layout.addWidget(self.viewer)

        # Botões
        buttons_layout = QHBoxLayout()
        self.btn_salvar = QPushButton("Salvar PDF")
        self.btn_descartar = QPushButton("Descartar")
        buttons_layout.addWidget(self.btn_salvar)
        buttons_layout.addWidget(self.btn_descartar)
        layout.addLayout(buttons_layout)

        # Conexões
        self.btn_salvar.clicked.connect(self._salvar_pdf)
        self.btn_descartar.clicked.connect(self._descartar_pdf)

    def _salvar_pdf(self):
        downloads_dir = Path.home() / "Downloads"
        downloads_dir.mkdir(exist_ok=True)
        destino = downloads_dir / Path(self.pdf_path).name

        try:
            shutil.move(self.pdf_path, destino)
            QMessageBox.information(self, "PDF Salvo", f"Arquivo salvo em:\n{destino}")
        except Exception as e:
            QMessageBox.warning(self, "Erro", f"Não foi possível salvar o PDF:\n{e}")
        self.close()

    def _descartar_pdf(self):
        try:
            if os.path.exists(self.pdf_path):
                os.remove(self.pdf_path)
        except Exception as e:
            print(f"Erro ao remover temporário: {e}")
        self.close()



def gerar_pdf(ordem: dict, output_path=None):
    """
    Gera PDF com:
    - topo: ORDEM DE SERVIÇO Nº [6 quadrados]
    - Dados do cliente
    - Dados do veículo
    - 2 tabelas lado a lado (serviços e produtos)
    - Totais (serviços, peças, geral)
    - Assinaturas
    """
    os_num = ordem.get("os_num") or str(ordem.get("id", ""))
    cliente_nome = ordem.get("cliente", "Cliente")
    safe_cliente = _limpar_nome_arquivo(cliente_nome)[:30] or "cliente"


    # Obtém a pasta Downloads do usuário
    downloads_dir = Path.home() / "Downloads"

    # Garante que a pasta existe (caso raro de ela ter sido removida)
    downloads_dir.mkdir(parents=True, exist_ok=True)

    nome_arquivo = f"OrdemServico_{os_num}_{safe_cliente}.pdf"
    # Se foi fornecido um caminho (ex: temporário), usa ele
    if output_path:
        caminho_pdf = Path(output_path)
    else:
        downloads_dir = Path.home() / "Downloads"
        downloads_dir.mkdir(parents=True, exist_ok=True)
        caminho_pdf = downloads_dir / nome_arquivo

    c = canvas.Canvas(str(caminho_pdf), pagesize=A4)


    largura, altura = A4
    margem = 40
    linha = altura - margem

    # Título
    c.setFont("Helvetica-Bold", 18)
    c.drawCentredString(largura / 2, linha, "ORDEM DE SERVIÇO")
    linha -= 30

    # Nº com 6 quadrados
    c.setFont("Helvetica", 11)
    c.drawString(margem, linha + 6, "Nº:")
    x = margem + 25
    os_text = str(os_num)
    # pad ou cortar para 6
    os_text = os_text[:6].ljust(6)
    box_size = 18
    for ch in os_text:
        c.rect(x, linha - 4, box_size, box_size)
        if ch.strip():
            # centraliza caractere no quadrado aproximadamente
            c.drawCentredString(x + box_size / 2, linha + 2, ch)
        x += box_size + 6
    # Data à direita
    data_text = ordem.get("data") or datetime.now().strftime("%Y-%m-%d")
    c.drawRightString(largura - margem, linha + 6, f"Data: {data_text}")
    linha -= 36

    # Dados do Cliente
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margem, linha, "DADOS DO CLIENTE")
    linha -= 16
    c.setFont("Helvetica", 10)
    cliente_campos = [
        ("Nome:", ordem.get("cliente", "")),
        ("T.E/R.G:", ordem.get("rg", "")),
        ("CNPJ:", ordem.get("cnpj", "")),
        ("Telefone:", ordem.get("tel", "")),
        ("Celular:", ordem.get("cel", "")),
        ("Data Nasc:", ordem.get("nasc", "")),
        ("Endereço:", ordem.get("endereco", "")),
        ("Cidade:", ordem.get("cidade", "")),
        ("UF:", ordem.get("uf", "")),
        ("CEP:", ordem.get("cep", "")),
    ]
    # desenhar 2 colunas para economia de espaço
    col_x = margem
    for i, (label, valor) in enumerate(cliente_campos):
        if i == 5:
            # mover para segunda coluna
            col_x = largura / 2
            linha = altura - margem - 100  # ajustar posição vertical da segunda coluna
        c.drawString(col_x, linha, f"{label} {valor}")
        linha -= 14
    # ajustar linha para abaixo dos dados do cliente
    linha = min(linha, altura - margem - 140)
    linha -= 10

    # Dados do Veículo
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margem, linha, "DADOS DO VEÍCULO")
    linha -= 16
    c.setFont("Helvetica", 10)
    veiculo_campos = [
        ("Marca:", ordem.get("marca", "")),
        ("Placa:", ordem.get("placa", "")),
        ("Tipo:", ordem.get("tipo", "")),
        ("Modelo:", ordem.get("modelo", "")),
    ]
    for label, valor in veiculo_campos:
        c.drawString(margem + 10, linha, f"{label} {valor}")
        linha -= 14

    linha -= 12

    # Área das tabelas lado a lado
    largura_disponivel = largura - margem * 2
    largura_tabela = (largura_disponivel - 20) / 2  # espaço entre tabelas
    altura_tabela = 180
    y_top = linha

    # Preparar dados para tabela 1 (SERVIÇOS)
    servicos = ordem.get("servicos", [])
    tabela1_data = [["QTD", "CÓDIGO", "DESCRIÇÃO DOS SERVIÇOS", "VALOR (R$)"]]
    if servicos:
        for s in servicos:
            # espera [qtd, codigo, descricao, valor]
            qtd = s[0] if len(s) > 0 else ""
            cod = s[1] if len(s) > 1 else ""
            desc = s[2] if len(s) > 2 else ""
            val = s[3] if len(s) > 3 else ""
            tabela1_data.append([str(qtd), str(cod), str(desc), f"{float(val):.2f}" if val != "" else ""])
    else:
        # linhas vazias para aparência
        for _ in range(5):
            tabela1_data.append(["", "", "", ""])

    t1 = Table(tabela1_data, colWidths=[40, 60, largura_tabela - 140, 60])
    t1.setStyle(
        TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.5, colors.black),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ALIGN", (3, 1), (3, -1), "RIGHT"),
        ])
    )
    t1.wrapOn(c, largura_tabela, altura_tabela)
    t1.drawOn(c, margem, y_top - altura_tabela)

    # Preparar dados para tabela 2 (PRODUTOS)
    produtos = ordem.get("produtos", [])
    tabela2_data = [["QTD", "DESCRIÇÃO PRODUTOS UTILIZADOS", "VALOR (R$)"]]
    if produtos:
        for p in produtos:
            qtd = p[0] if len(p) > 0 else ""
            desc = p[1] if len(p) > 1 else ""
            val = p[2] if len(p) > 2 else ""
            tabela2_data.append([str(qtd), str(desc), f"{float(val):.2f}" if val != "" else ""])
    else:
        for _ in range(5):
            tabela2_data.append(["", "", ""])

    t2 = Table(tabela2_data, colWidths=[40, largura_tabela - 100, 60])
    t2.setStyle(
        TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.5, colors.black),
            ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ALIGN", (2, 1), (2, -1), "RIGHT"),
        ])
    )
    t2.wrapOn(c, largura_tabela, altura_tabela)
    t2.drawOn(c, margem + largura_tabela + 20, y_top - altura_tabela)

    linha = y_top - altura_tabela - 20

    # Totais
    total_serv = ordem.get("total_servicos", 0.0) or 0.0
    total_pecas = ordem.get("total_pecas", 0.0) or 0.0
    total_geral = ordem.get("total_geral", 0.0) or total_serv + total_pecas

    c.setFont("Helvetica-Bold", 11)
    c.drawString(margem, linha, f"TOTAL SERVIÇOS: R$ {float(total_serv):.2f}")
    c.drawString(margem + 220, linha, f"TOTAL PEÇAS: R$ {float(total_pecas):.2f}")
    c.drawString(margem + 440, linha, f"TOTAL GERAL: R$ {float(total_geral):.2f}")
    linha -= 60

    # Assinaturas
    c.line(margem, linha, margem + 250, linha)
    c.drawString(margem + 30, linha - 15, "RESPONSÁVEL PELA RETÍFICA")

    c.line(margem + 300, linha, margem + 550, linha)
    c.drawString(margem + 330, linha - 15, "DE ACORDO / PROPRIETÁRIO")

    c.save()
    time.sleep(0.2)
    return str(caminho_pdf)


# ---------------- Formulário OS (com tabelas lado a lado) ----------------

class FormOrdemServico(QtWidgets.QWidget):
    salvar_signal = QtCore.pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QtWidgets.QVBoxLayout(self)

        form_grid = QtWidgets.QGridLayout()
        # Linha 0: OS Nº (6 boxes) e status
        self.input_os_num = QtWidgets.QLineEdit()
        self.input_os_num.setPlaceholderText("Até 6 caracteres")
        self.input_os_num.setMaxLength(6)
        self.input_data = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.input_data.setCalendarPopup(True)
        self.input_data.setDisplayFormat("yyyy-MM-dd")
        self.input_status = QtWidgets.QComboBox()
        self.input_status.addItems(["Aberta", "Em Andamento", "Concluída", "Cancelada"])
        form_grid.addWidget(QtWidgets.QLabel("Nº OS:"), 0, 0)
        form_grid.addWidget(self.input_os_num, 0, 1)
        form_grid.addWidget(QtWidgets.QLabel("Data:"), 0, 2)
        form_grid.addWidget(self.input_data, 0, 3)
        form_grid.addWidget(QtWidgets.QLabel("Status:"), 0, 4)
        form_grid.addWidget(self.input_status, 0, 5)

        # Dados do cliente (coluna grande)
        self.input_cliente = QtWidgets.QLineEdit()
        self.input_rg = QtWidgets.QLineEdit()
        self.input_cnpj = QtWidgets.QLineEdit()
        self.input_tel = QtWidgets.QLineEdit()
        self.input_cel = QtWidgets.QLineEdit()
        self.input_nasc = QtWidgets.QDateEdit()
        self.input_nasc.setCalendarPopup(True)
        self.input_nasc.setDisplayFormat("yyyy-MM-dd")
        self.input_endereco = QtWidgets.QLineEdit()
        self.input_cidade = QtWidgets.QLineEdit()
        self.input_uf = QtWidgets.QLineEdit()
        self.input_cep = QtWidgets.QLineEdit()

        form_grid.addWidget(QtWidgets.QLabel("Cliente:"), 1, 0)
        form_grid.addWidget(self.input_cliente, 1, 1, 1, 5)
        form_grid.addWidget(QtWidgets.QLabel("T.E/R.G:"), 2, 0)
        form_grid.addWidget(self.input_rg, 2, 1)
        form_grid.addWidget(QtWidgets.QLabel("CNPJ:"), 2, 2)
        form_grid.addWidget(self.input_cnpj, 2, 3)
        form_grid.addWidget(QtWidgets.QLabel("Telefone:"), 2, 4)
        form_grid.addWidget(self.input_tel, 2, 5)

        form_grid.addWidget(QtWidgets.QLabel("Celular:"), 3, 0)
        form_grid.addWidget(self.input_cel, 3, 1)
        form_grid.addWidget(QtWidgets.QLabel("Data Nasc:"), 3, 2)
        form_grid.addWidget(self.input_nasc, 3, 3)
        form_grid.addWidget(QtWidgets.QLabel("CEP:"), 3, 4)
        form_grid.addWidget(self.input_cep, 3, 5)

        form_grid.addWidget(QtWidgets.QLabel("Endereço:"), 4, 0)
        form_grid.addWidget(self.input_endereco, 4, 1, 1, 3)
        form_grid.addWidget(QtWidgets.QLabel("Cidade:"), 4, 4)
        form_grid.addWidget(self.input_cidade, 4, 5)
        form_grid.addWidget(QtWidgets.QLabel("UF:"), 5, 4)
        form_grid.addWidget(self.input_uf, 5, 5)

        # Dados do veículo
        self.input_marca = QtWidgets.QLineEdit()
        self.input_placa = QtWidgets.QLineEdit()
        self.input_tipo = QtWidgets.QLineEdit()
        self.input_modelo = QtWidgets.QLineEdit()
        form_grid.addWidget(QtWidgets.QLabel("Marca:"), 6, 0)
        form_grid.addWidget(self.input_marca, 6, 1)
        form_grid.addWidget(QtWidgets.QLabel("Placa:"), 6, 2)
        form_grid.addWidget(self.input_placa, 6, 3)
        form_grid.addWidget(QtWidgets.QLabel("Tipo:"), 6, 4)
        form_grid.addWidget(self.input_tipo, 6, 5)
        form_grid.addWidget(QtWidgets.QLabel("Modelo:"), 7, 0)
        form_grid.addWidget(self.input_modelo, 7, 1, 1, 5)

        layout.addLayout(form_grid)

        # Tabelas lado a lado: Serviços e Produtos
        tables_layout = QtWidgets.QHBoxLayout()

        # Serviços table
        servicos_group = QtWidgets.QGroupBox("Serviços")
        servicos_layout = QtWidgets.QVBoxLayout(servicos_group)
        self.table_servicos = QtWidgets.QTableWidget(0, 4)
        self.table_servicos.setHorizontalHeaderLabels(["QTD", "CÓDIGO", "DESCRIÇÃO", "VALOR"])
        self.table_servicos.horizontalHeader().setStretchLastSection(True)
        servicos_buttons = QtWidgets.QHBoxLayout()
        self.btn_add_serv = QtWidgets.QPushButton("Adicionar Serviço")
        self.btn_del_serv = QtWidgets.QPushButton("Remover Serviço")
        servicos_buttons.addWidget(self.btn_add_serv)
        servicos_buttons.addWidget(self.btn_del_serv)
        servicos_layout.addWidget(self.table_servicos)
        servicos_layout.addLayout(servicos_buttons)

        # Produtos table
        produtos_group = QtWidgets.QGroupBox("Produtos Utilizados")
        produtos_layout = QtWidgets.QVBoxLayout(produtos_group)
        self.table_produtos = QtWidgets.QTableWidget(0, 3)
        self.table_produtos.setHorizontalHeaderLabels(["QTD", "DESCRIÇÃO", "VALOR"])
        self.table_produtos.horizontalHeader().setStretchLastSection(True)
        produtos_buttons = QtWidgets.QHBoxLayout()
        self.btn_add_prod = QtWidgets.QPushButton("Adicionar Produto")
        self.btn_del_prod = QtWidgets.QPushButton("Remover Produto")
        produtos_buttons.addWidget(self.btn_add_prod)
        produtos_buttons.addWidget(self.btn_del_prod)
        produtos_layout.addWidget(self.table_produtos)
        produtos_layout.addLayout(produtos_buttons)

        tables_layout.addWidget(servicos_group, 1)
        tables_layout.addWidget(produtos_group, 1)

        layout.addLayout(tables_layout)

        # Totais
        tot_layout = QtWidgets.QHBoxLayout()
        self.lbl_total_serv = QtWidgets.QLabel("Total Serviços: R$ 0.00")
        self.lbl_total_pecas = QtWidgets.QLabel("Total Peças: R$ 0.00")
        self.lbl_total_geral = QtWidgets.QLabel("Total Geral: R$ 0.00")
        tot_layout.addWidget(self.lbl_total_serv)
        tot_layout.addWidget(self.lbl_total_pecas)
        tot_layout.addWidget(self.lbl_total_geral)
        layout.addLayout(tot_layout)

        # Descrição geral e botões
        self.input_descricao = QtWidgets.QPlainTextEdit()
        layout.addWidget(QtWidgets.QLabel("Observações / Descrição geral:"))
        layout.addWidget(self.input_descricao)

        btn_layout = QtWidgets.QHBoxLayout()
        self.btn_salvar = QtWidgets.QPushButton("Salvar")
        self.btn_cancelar = QtWidgets.QPushButton("Cancelar")
        self.btn_gerar_pdf = QtWidgets.QPushButton("Gerar PDF (Preview e Salvar)")
        btn_layout.addWidget(self.btn_salvar)
        btn_layout.addWidget(self.btn_cancelar)
        btn_layout.addWidget(self.btn_gerar_pdf)
        layout.addLayout(btn_layout)

        # Signals
        self.btn_add_serv.clicked.connect(self._add_servico_row)
        self.btn_del_serv.clicked.connect(self._del_servico_row)
        self.btn_add_prod.clicked.connect(self._add_produto_row)
        self.btn_del_prod.clicked.connect(self._del_produto_row)
        self.btn_salvar.clicked.connect(self._salvar_clicked)
        self.btn_cancelar.clicked.connect(self._cancelar_clicked)
        self.btn_gerar_pdf.clicked.connect(self._gerar_pdf_clicked)
        # recalcular totais ao editar células
        self.table_servicos.itemChanged.connect(self._recalcular_totais)
        self.table_produtos.itemChanged.connect(self._recalcular_totais)

    def limpar(self):
        self.input_os_num.clear()
        self.input_cliente.clear()
        self.input_rg.clear()
        self.input_cnpj.clear()
        self.input_tel.clear()
        self.input_cel.clear()
        self.input_nasc.setDate(QtCore.QDate.currentDate())
        self.input_endereco.clear()
        self.input_cidade.clear()
        self.input_uf.clear()
        self.input_cep.clear()
        self.input_marca.clear()
        self.input_placa.clear()
        self.input_tipo.clear()
        self.input_modelo.clear()
        self.table_servicos.setRowCount(0)
        self.table_produtos.setRowCount(0)
        self.lbl_total_serv.setText("Total Serviços: R$ 0.00")
        self.lbl_total_pecas.setText("Total Peças: R$ 0.00")
        self.lbl_total_geral.setText("Total Geral: R$ 0.00")
        self.input_descricao.clear()
        self.input_data.setDate(QtCore.QDate.currentDate())
        self.input_status.setCurrentIndex(0)

    def preencher(self, dados_row):
        # dados_row é sqlite3.Row ou dict
        self.input_os_num.setText(str(dados_row.get("os_num", "") or ""))
        self.input_cliente.setText(dados_row.get("cliente", "") or "")
        self.input_rg.setText(dados_row.get("rg", "") or "")
        self.input_cnpj.setText(dados_row.get("cnpj", "") or "")
        self.input_tel.setText(dados_row.get("tel", "") or "")
        self.input_cel.setText(dados_row.get("cel", "") or "")
        nasc = dados_row.get("nasc", "")
        if nasc:
            qd = QtCore.QDate.fromString(nasc, "yyyy-MM-dd")
            if qd.isValid():
                self.input_nasc.setDate(qd)
        self.input_endereco.setText(dados_row.get("endereco", "") or "")
        self.input_cidade.setText(dados_row.get("cidade", "") or "")
        self.input_uf.setText(dados_row.get("uf", "") or "")
        self.input_cep.setText(dados_row.get("cep", "") or "")

        self.input_marca.setText(dados_row.get("marca", "") or "")
        self.input_placa.setText(dados_row.get("placa", "") or "")
        self.input_tipo.setText(dados_row.get("tipo", "") or "")
        self.input_modelo.setText(dados_row.get("modelo", "") or "")

        # preencher tabelas de servicos/produtos a partir dos JSONs
        serv_json = dados_row.get("servicos_json") or "[]"
        prod_json = dados_row.get("produtos_json") or "[]"
        try:
            serv_list = json.loads(serv_json)
        except Exception:
            serv_list = []
        try:
            prod_list = json.loads(prod_json)
        except Exception:
            prod_list = []

        self.table_servicos.setRowCount(0)
        for s in serv_list:
            r = self.table_servicos.rowCount()
            self.table_servicos.insertRow(r)
            for c, val in enumerate([s[0] if len(s) > 0 else "", s[1] if len(s) > 1 else "", s[2] if len(s) > 2 else "", s[3] if len(s) > 3 else ""]):
                itm = QtWidgets.QTableWidgetItem(str(val))
                self.table_servicos.setItem(r, c, itm)

        self.table_produtos.setRowCount(0)
        for p in prod_list:
            r = self.table_produtos.rowCount()
            self.table_produtos.insertRow(r)
            for c, val in enumerate([p[0] if len(p) > 0 else "", p[1] if len(p) > 1 else "", p[2] if len(p) > 2 else ""]):
                itm = QtWidgets.QTableWidgetItem(str(val))
                self.table_produtos.setItem(r, c, itm)

        # Totais
        total_serv = float(dados_row.get("total_servicos") or 0)
        total_pecas = float(dados_row.get("total_pecas") or 0)
        total_geral = float(dados_row.get("total_geral") or (total_serv + total_pecas))
        self.lbl_total_serv.setText(f"Total Serviços: R$ {total_serv:.2f}")
        self.lbl_total_pecas.setText(f"Total Peças: R$ {total_pecas:.2f}")
        self.lbl_total_geral.setText(f"Total Geral: R$ {total_geral:.2f}")

        self.input_descricao.setPlainText(dados_row.get("descricao", "") or "")
        data_str = dados_row.get("data", "")
        if data_str:
            qd = QtCore.QDate.fromString(data_str, "yyyy-MM-dd")
            if qd.isValid():
                self.input_data.setDate(qd)
        idx = self.input_status.findText(dados_row.get("status", "Aberta"))
        if idx >= 0:
            self.input_status.setCurrentIndex(idx)

    # Tabela manipulators
    def _add_servico_row(self):
        r = self.table_servicos.rowCount()
        self.table_servicos.insertRow(r)
        # colocar itens vazios
        for c in range(4):
            self.table_servicos.setItem(r, c, QtWidgets.QTableWidgetItem(""))

    def _del_servico_row(self):
        sel = self.table_servicos.selectionModel().selectedRows()
        for s in sorted(sel, reverse=True):
            self.table_servicos.removeRow(s.row())
        self._recalcular_totais()

    def _add_produto_row(self):
        r = self.table_produtos.rowCount()
        self.table_produtos.insertRow(r)
        for c in range(3):
            self.table_produtos.setItem(r, c, QtWidgets.QTableWidgetItem(""))

    def _del_produto_row(self):
        sel = self.table_produtos.selectionModel().selectedRows()
        for s in sorted(sel, reverse=True):
            self.table_produtos.removeRow(s.row())
        self._recalcular_totais()

    def _recalcular_totais(self):
        # total serviços = soma coluna 3
        total_serv = 0.0
        for r in range(self.table_servicos.rowCount()):
            item = self.table_servicos.item(r, 3)
            if item:
                try:
                    total_serv += float(str(item.text()).replace(",", ".") or 0)
                except Exception:
                    pass
        total_pecas = 0.0
        for r in range(self.table_produtos.rowCount()):
            item = self.table_produtos.item(r, 2)
            if item:
                try:
                    total_pecas += float(str(item.text()).replace(",", ".") or 0)
                except Exception:
                    pass
        total_geral = total_serv + total_pecas
        self.lbl_total_serv.setText(f"Total Serviços: R$ {total_serv:.2f}")
        self.lbl_total_pecas.setText(f"Total Peças: R$ {total_pecas:.2f}")
        self.lbl_total_geral.setText(f"Total Geral: R$ {total_geral:.2f}")

    def _coletar_servicos(self):
        lista = []
        for r in range(self.table_servicos.rowCount()):
            qtd = self.table_servicos.item(r, 0).text() if self.table_servicos.item(r, 0) else ""
            cod = self.table_servicos.item(r, 1).text() if self.table_servicos.item(r, 1) else ""
            desc = self.table_servicos.item(r, 2).text() if self.table_servicos.item(r, 2) else ""
            val = self.table_servicos.item(r, 3).text() if self.table_servicos.item(r, 3) else ""
            # tentar converter valor
            try:
                v = float(str(val).replace(",", "."))
            except Exception:
                v = 0.0
            lista.append([qtd, cod, desc, v])
        return lista

    def _coletar_produtos(self):
        lista = []
        for r in range(self.table_produtos.rowCount()):
            qtd = self.table_produtos.item(r, 0).text() if self.table_produtos.item(r, 0) else ""
            desc = self.table_produtos.item(r, 1).text() if self.table_produtos.item(r, 1) else ""
            val = self.table_produtos.item(r, 2).text() if self.table_produtos.item(r, 2) else ""
            try:
                v = float(str(val).replace(",", "."))
            except Exception:
                v = 0.0
            lista.append([qtd, desc, v])
        return lista

    def _salvar_clicked(self):
        dados = self._montar_ordem_from_form()
        # validações mínimas
        if not dados.get("cliente"):
            QtWidgets.QMessageBox.warning(self, "Aviso", "Preencha o nome do cliente.")
            return
        # emite sinal com o dicionário
        self.salvar_signal.emit(dados)

    def _cancelar_clicked(self):
        parent = self.parent()
        # volta para aba principal (index 0) se existir
        if isinstance(parent, QtWidgets.QTabWidget):
            parent.setCurrentIndex(0)

    def _gerar_pdf_clicked(self):
        dados = self._montar_ordem_from_form()

        # recalcula totais antes
        serv = dados.get("servicos", [])
        prod = dados.get("produtos", [])
        total_serv = sum([float(s[3] or 0) for s in serv])
        total_pecas = sum([float(p[2] or 0) for p in prod])
        dados["total_servicos"] = total_serv
        dados["total_pecas"] = total_pecas
        dados["total_geral"] = total_serv + total_pecas

        # Gera PDF temporário
        tmp_dir = tempfile.gettempdir()
        cliente = dados.get("cliente", "cliente")
        os_num = dados.get("os_num", "000000")
        safe_name = f"OrdemServico_{os_num}_{_limpar_nome_arquivo(cliente)}.pdf"
        tmp_path = os.path.join(tmp_dir, safe_name)

        # Cria PDF temporário
        gerar_pdf(dados, output_path=tmp_path)

        # Mostra preview
        preview = PDFPreviewDialog(tmp_path, self)
        preview.exec_()


    def _montar_ordem_from_form(self):
        servicos = self._coletar_servicos()
        produtos = self._coletar_produtos()
        total_serv = sum([float(s[3] or 0) for s in servicos])
        total_pecas = sum([float(p[2] or 0) for p in produtos])
        total_geral = total_serv + total_pecas
        ordem = {
            "os_num": self.input_os_num.text().strip(),
            "cliente": self.input_cliente.text().strip(),
            "rg": self.input_rg.text().strip(),
            "cnpj": self.input_cnpj.text().strip(),
            "tel": self.input_tel.text().strip(),
            "cel": self.input_cel.text().strip(),
            "nasc": self.input_nasc.date().toString("yyyy-MM-dd"),
            "endereco": self.input_endereco.text().strip(),
            "cidade": self.input_cidade.text().strip(),
            "uf": self.input_uf.text().strip(),
            "cep": self.input_cep.text().strip(),
            "marca": self.input_marca.text().strip(),
            "placa": self.input_placa.text().strip(),
            "tipo": self.input_tipo.text().strip(),
            "modelo": self.input_modelo.text().strip(),
            "servicos": servicos,
            "produtos": produtos,
            "total_servicos": total_serv,
            "total_pecas": total_pecas,
            "total_geral": total_geral,
            "data": self.input_data.date().toString("yyyy-MM-dd"),
            "status": self.input_status.currentText(),
            "descricao": self.input_descricao.toPlainText().strip(),
        }
        return ordem

# ---------------- Janela principal ----------------

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sistema de Ordens de Serviço - PyQt5 (Layout Ajustado)")
        self.resize(1100, 700)
        self.conn = conectar()

        self.tabs = QtWidgets.QTabWidget()
        self.setCentralWidget(self.tabs)

        # Aba lista
        self.page_lista = QtWidgets.QWidget()
        self.tabs.addTab(self.page_lista, "Ordens de Serviço")
        self._setup_lista()

        # Aba formulário
        self.page_form = FormOrdemServico(self.tabs)
        self.tabs.addTab(self.page_form, "Formulário OS")
        self.page_form.salvar_signal.connect(self._salvar_os)

        self._carregar_tabela()

    def _setup_lista(self):
        layout = QtWidgets.QVBoxLayout(self.page_lista)
        top_layout = QtWidgets.QHBoxLayout()
        self.input_busca = QtWidgets.QLineEdit()
        self.input_busca.setPlaceholderText("Buscar por cliente...")
        self.btn_buscar = QtWidgets.QPushButton("Buscar")
        self.btn_limpar = QtWidgets.QPushButton("Limpar")
        self.btn_nova = QtWidgets.QPushButton("Nova OS")
        top_layout.addWidget(self.input_busca)
        top_layout.addWidget(self.btn_buscar)
        top_layout.addWidget(self.btn_limpar)
        top_layout.addWidget(self.btn_nova)
        layout.addLayout(top_layout)

        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["ID", "Nº OS", "Cliente", "Data", "Status", "Total Geral", "Descrição"])
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSortingEnabled(True)
        layout.addWidget(self.table)

        btns = QtWidgets.QHBoxLayout()
        self.btn_edit = QtWidgets.QPushButton("Editar")
        self.btn_del = QtWidgets.QPushButton("Excluir")
        self.btn_pdf = QtWidgets.QPushButton("Gerar PDF")
        btns.addWidget(self.btn_edit)
        btns.addWidget(self.btn_del)
        btns.addWidget(self.btn_pdf)
        layout.addLayout(btns)

        # conexões
        self.btn_buscar.clicked.connect(lambda: self._carregar_tabela(self.input_busca.text().strip()))
        self.btn_limpar.clicked.connect(lambda: [self.input_busca.clear(), self._carregar_tabela()])
        self.btn_nova.clicked.connect(self._abrir_form_adicionar)
        self.btn_edit.clicked.connect(self._abrir_form_editar)
        self.btn_del.clicked.connect(self._excluir_os)
        self.btn_pdf.clicked.connect(self._gerar_pdf)

    def _carregar_tabela(self, filtro=None):
        # Desativa ordenação temporariamente
        self.table.setSortingEnabled(False)
        rows = listar_todos(self.conn, filtro_cliente=filtro)

        # Limpa tabela antes de recarregar
        self.table.setRowCount(0)

        for row in rows:
            try:
                # Converte sqlite3.Row para dict, para evitar problemas de tipo
                if not isinstance(row, dict):
                    row = dict(row)

                r = self.table.rowCount()
                self.table.insertRow(r)

                idv = row.get("id", "")
                os_num = row.get("os_num", "") or ""
                cliente = row.get("cliente", "") or ""
                data = row.get("data", "") or ""
                status = row.get("status", "") or ""
                total = float(row.get("total_geral") or 0)
                descricao = (row.get("descricao") or "")[:80]

                valores = [
                    str(idv),
                    str(os_num),
                    str(cliente),
                    str(data),
                    str(status),
                    f"{total:.2f}",
                    descricao
                ]

                for c, val in enumerate(valores):
                    item = QtWidgets.QTableWidgetItem(val)
                    # Centraliza valores numéricos
                    if c in (0, 5):
                        item.setTextAlignment(QtCore.Qt.AlignCenter)
                    self.table.setItem(r, c, item)

            except Exception as e:
                print(f"[ERRO ao carregar linha]: {e}")

        # Reativa ordenação
        self.table.setSortingEnabled(True)


    def _obter_selecao(self):
        sel = self.table.selectionModel().selectedRows()
        if not sel:
            return None
        r = sel[0].row()
        id_text = self.table.item(r, 0).text()
        if not id_text:
            return None
        idv = int(id_text)
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM ordens_servico WHERE id=?", (idv,))
        row = cursor.fetchone()
        if not row:
            return None
        # converte para dict para uso seguro em .get()
        return dict(row)


    def _abrir_form_adicionar(self):
        self.page_form.limpar()
        self.tabs.setCurrentIndex(1)

    def _abrir_form_editar(self):
        dados = self._obter_selecao()
        if not dados:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Selecione uma OS para editar.")
            return
        self.page_form.preencher(dados)
        self.tabs.setCurrentIndex(1)

    def _salvar_os(self, dados):
        # se houver id na seleção atual (quando editando), atualiza; caso contrário insere
        sel = self.table.selectionModel().selectedRows()
        if sel:
            # pegar id selecionado
            r = sel[0].row()
            id_text = self.table.item(r, 0).text()
            try:
                idv = int(id_text)
            except Exception:
                idv = None
        else:
            idv = None

        # se idv for None mas já existir uma OS com esse os_num, considerar inserir mesmo assim
        if idv:
            atualizar_os(self.conn, idv, dados)
            QtWidgets.QMessageBox.information(self, "Sucesso", "OS atualizada com sucesso.")
        else:
            novo_id = inserir_os(self.conn, dados)
            QtWidgets.QMessageBox.information(self, "Sucesso", f"OS adicionada com sucesso (ID {novo_id}).")
        self._carregar_tabela()
        self.tabs.setCurrentIndex(0)

    def _excluir_os(self):
        dados = self._obter_selecao()
        if not dados:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Selecione uma OS para excluir.")
            return
        confirm = QtWidgets.QMessageBox.question(self, "Confirmação",
                                                 f"Deseja excluir OS ID {dados['id']}?",
                                                 QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
        if confirm == QtWidgets.QMessageBox.Yes:
            excluir_os_db(self.conn, dados["id"])
            self._carregar_tabela()

    def _gerar_pdf(self):
        from pathlib import Path
        import tempfile
        import os

        dados = self._obter_selecao()
        if not dados:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Selecione uma OS para gerar PDF.")
            return

        # cria PDF temporário
        tmp_dir = tempfile.gettempdir()
        cliente = dados.get("cliente", "cliente")
        os_num = dados.get("os_num", str(dados.get("id", "")))
        safe_name = f"OrdemServico_{os_num}_{_limpar_nome_arquivo(cliente)}.pdf"
        tmp_path = os.path.join(tmp_dir, safe_name)

        # gera PDF temporário
        gerar_pdf(dados, output_path=tmp_path)

        # abre preview com opção de salvar
        preview = PDFPreviewDialog(tmp_path, self)
        preview.exec_()


    def closeEvent(self, event):
        try:
            if self.conn:
                self.conn.close()
        except Exception:
            pass
        event.accept()

# ---------------- Execução ----------------

def main():
    app = QtWidgets.QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
