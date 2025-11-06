"""
Ordem de Servi\u00e7o - Aplicativo Desktop em PyQt5
Arquivo: ordem_servico_pyqt.py

Funcionalidades:
- Interface com PyQt5 (formul\u00e1rio e tabela)
- CRUD completo (SQLite)
- Busca / filtro por cliente e por data
- Gera PDF da ordem de servi\u00e7o usando reportlab
- Valida\u00e7\u00f5es b\u00e1sicas e feedback ao usu\u00e1rio

Depend\u00eancias:
pip install PyQt5 reportlab

Execute:
python ordem_servico_pyqt.py

"""

import sys
import sqlite3
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from PyQt5 import QtWidgets, QtCore, QtGui
from reportlab.lib import colors

DB_FILENAME = "os_sqlite.db"

# ---------- Database utilities ----------

def conectar():
    conn = sqlite3.connect(DB_FILENAME)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS ordens_servico (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente TEXT NOT NULL,
            descricao TEXT NOT NULL,
            valor REAL NOT NULL,
            data TEXT NOT NULL,
            status TEXT DEFAULT 'Aberta'
        )
        """
    )
    conn.commit()
    return conn


def inserir_os(conn, cliente, descricao, valor, data, status="Aberta"):
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO ordens_servico (cliente, descricao, valor, data, status) VALUES (?, ?, ?, ?, ?)",
        (cliente, descricao, valor, data, status),
    )
    conn.commit()
    return cursor.lastrowid


def atualizar_os(conn, os_id, cliente, descricao, valor, data, status):
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE ordens_servico SET cliente=?, descricao=?, valor=?, data=?, status=? WHERE id=?",
        (cliente, descricao, valor, data, status, os_id),
    )
    conn.commit()


def excluir_os_db(conn, os_id):
    cursor = conn.cursor()
    cursor.execute("DELETE FROM ordens_servico WHERE id=?", (os_id,))
    conn.commit()


def listar_todos(conn, filtro_cliente=None, data_inicio=None, data_fim=None):
    cursor = conn.cursor()
    query = "SELECT id, cliente, descricao, valor, data, status FROM ordens_servico"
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


# ---------- PDF generator ----------



def gerar_pdf(ordem: dict):
    nome_arquivo = f"OrdemServico_{ordem['id']}.pdf"
    c = canvas.Canvas(nome_arquivo, pagesize=A4)
    largura, altura = A4
    margem = 40
    linha = altura - margem

    # --- Título e número da OS ---
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(largura / 2, linha, "ORDEM DE SERVIÇO")
    linha -= 30
    c.setFont("Helvetica", 12)
    c.drawString(margem, linha, "Nº:")

    # 6 quadrados para o número
    x = margem + 25
    os_num = str(ordem.get("id", "")).ljust(6)
    for i, ch in enumerate(os_num[:6]):
        c.rect(x, linha - 5, 15, 15)
        if ch.strip():
            c.drawString(x + 5, linha - 2, ch)
        x += 20
    linha -= 35

    # --- Dados do Cliente ---
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margem, linha, "DADOS DO CLIENTE:")
    linha -= 18
    c.setFont("Helvetica", 10)

    dados_cliente = [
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
    for label, valor in dados_cliente:
        c.drawString(margem + 10, linha, f"{label} {valor}")
        linha -= 14

    linha -= 10
    # --- Dados do Veículo ---
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margem, linha, "DADOS DO VEÍCULO:")
    linha -= 18
    c.setFont("Helvetica", 10)

    dados_veiculo = [
        ("Marca:", ordem.get("marca", "")),
        ("Placa:", ordem.get("placa", "")),
        ("Tipo:", ordem.get("tipo", "")),
        ("Modelo:", ordem.get("modelo", "")),
    ]
    for label, valor in dados_veiculo:
        c.drawString(margem + 10, linha, f"{label} {valor}")
        linha -= 14

    linha -= 15

    # --- Tabelas lado a lado ---
    largura_tabela = (largura - margem * 2 - 20) / 2
    altura_tabela = 120
    y_top = linha

    # Tabela 1: Serviços
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margem, y_top, "SERVIÇOS")
    c.setFont("Helvetica", 9)
    tabela1 = [["QTD", "CÓDIGO", "DESCRIÇÃO DOS SERVIÇOS", "VALOR (R$)"]]
    tabela1 += ordem.get("servicos", [["", "", "", ""] for _ in range(5)])

    from reportlab.platypus import Table, TableStyle
    t1 = Table(tabela1, colWidths=[30, 60, 150, 60])
    t1.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, colors.black),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("ALIGN", (3, 1), (3, -1), "RIGHT"),
    ]))
    t1.wrapOn(c, largura_tabela, altura_tabela)
    t1.drawOn(c, margem, y_top - altura_tabela)

    # Tabela 2: Produtos
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margem + largura_tabela + 20, y_top, "PRODUTOS UTILIZADOS")
    tabela2 = [["QTD", "DESCRIÇÃO PRODUTOS UTILIZADOS", "VALOR (R$)"]]
    tabela2 += ordem.get("produtos", [["", "", ""] for _ in range(5)])
    t2 = Table(tabela2, colWidths=[30, 180, 60])
    t2.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, colors.black),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("ALIGN", (2, 1), (2, -1), "RIGHT"),
    ]))
    t2.wrapOn(c, largura_tabela, altura_tabela)
    t2.drawOn(c, margem + largura_tabela + 20, y_top - altura_tabela)

    linha = y_top - altura_tabela - 40

    # --- Totais ---
    total_serv = ordem.get("total_servicos", 0)
    total_pecas = ordem.get("total_pecas", 0)
    total_geral = total_serv + total_pecas

    c.setFont("Helvetica-Bold", 11)
    c.drawString(margem, linha, f"TOTAL SERVIÇOS: R$ {total_serv:.2f}")
    c.drawString(margem + 200, linha, f"TOTAL PEÇAS: R$ {total_pecas:.2f}")
    c.drawString(margem + 400, linha, f"TOTAL GERAL: R$ {total_geral:.2f}")

    linha -= 80
    # --- Assinaturas ---
    c.line(margem, linha, margem + 250, linha)
    c.drawString(margem + 40, linha - 15, "RESPONSÁVEL PELA RETÍFICA")

    c.line(margem + 300, linha, margem + 550, linha)
    c.drawString(margem + 340, linha - 15, "DE ACORDO / PROPRIETÁRIO")

    c.save()
    return nome_arquivo


# ---------- Formulário OS (aba 2) ----------

class FormOrdemServico(QtWidgets.QWidget):
    salvar_signal = QtCore.pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        layout = QtWidgets.QFormLayout(self)

        self.input_id = QtWidgets.QLineEdit()
        self.input_id.setReadOnly(True)

        self.input_cliente = QtWidgets.QLineEdit()
        self.input_descricao = QtWidgets.QPlainTextEdit()
        self.input_valor = QtWidgets.QLineEdit()
        self.input_valor.setValidator(QtGui.QDoubleValidator(0.0, 9999999.99, 2))
        self.input_data = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.input_data.setCalendarPopup(True)
        self.input_data.setDisplayFormat("yyyy-MM-dd")
        self.input_status = QtWidgets.QComboBox()
        self.input_status.addItems(["Aberta", "Em Andamento", "Concluída", "Cancelada"])

        layout.addRow("ID:", self.input_id)
        layout.addRow("Cliente:", self.input_cliente)
        layout.addRow("Descrição:", self.input_descricao)
        layout.addRow("Valor (R$):", self.input_valor)
        layout.addRow("Data:", self.input_data)
        layout.addRow("Status:", self.input_status)

        btn_layout = QtWidgets.QHBoxLayout()
        self.btn_salvar = QtWidgets.QPushButton("Salvar")
        self.btn_cancelar = QtWidgets.QPushButton("Cancelar")
        btn_layout.addWidget(self.btn_salvar)
        btn_layout.addWidget(self.btn_cancelar)
        layout.addRow(btn_layout)

        self.btn_salvar.clicked.connect(self._salvar)
        self.btn_cancelar.clicked.connect(self._cancelar)

    def limpar(self):
        self.input_id.clear()
        self.input_cliente.clear()
        self.input_descricao.clear()
        self.input_valor.clear()
        self.input_data.setDate(QtCore.QDate.currentDate())
        self.input_status.setCurrentIndex(0)

    def preencher(self, dados):
        self.input_id.setText(str(dados.get("id", "")))
        self.input_cliente.setText(dados.get("cliente", ""))
        self.input_descricao.setPlainText(dados.get("descricao", ""))
        self.input_valor.setText(str(dados.get("valor", "")))
        data_str = dados.get("data", "")
        if data_str:
            qdate = QtCore.QDate.fromString(data_str, "yyyy-MM-dd")
            if qdate.isValid():
                self.input_data.setDate(qdate)
        idx = self.input_status.findText(dados.get("status", "Aberta"))
        if idx >= 0:
            self.input_status.setCurrentIndex(idx)

    def _salvar(self):
        data = {
            "id": self.input_id.text(),
            "cliente": self.input_cliente.text().strip(),
            "descricao": self.input_descricao.toPlainText().strip(),
            "valor": self.input_valor.text().strip(),
            "data": self.input_data.date().toString("yyyy-MM-dd"),
            "status": self.input_status.currentText()
        }
        self.salvar_signal.emit(data)

    def _cancelar(self):
        self.parent().setCurrentIndex(0)



# ---------- Janela principal ----------

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sistema de Ordens de Serviço - PyQt5")
        self.resize(1000, 600)
        self.conn = conectar()

        self.tabs = QtWidgets.QTabWidget()
        self.setCentralWidget(self.tabs)

        # Aba 1: tabela
        self.page_lista = QtWidgets.QWidget()
        self.tabs.addTab(self.page_lista, "Ordens de Serviço")
        self._setup_lista()

        # Aba 2: formulário
        self.page_form = FormOrdemServico()
        self.tabs.addTab(self.page_form, "Formulário OS")

        self.page_form.salvar_signal.connect(self._salvar_os)

        self._carregar_tabela()

    def _setup_lista(self):
        layout = QtWidgets.QVBoxLayout(self.page_lista)

        # Filtro
        filtro_layout = QtWidgets.QHBoxLayout()
        self.input_busca = QtWidgets.QLineEdit()
        self.input_busca.setPlaceholderText("Buscar por cliente...")
        self.btn_buscar = QtWidgets.QPushButton("Buscar")
        self.btn_limpar = QtWidgets.QPushButton("Limpar Filtro")
        filtro_layout.addWidget(self.input_busca)
        filtro_layout.addWidget(self.btn_buscar)
        filtro_layout.addWidget(self.btn_limpar)
        layout.addLayout(filtro_layout)

        # Tabela
        self.table = QtWidgets.QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["ID", "Cliente", "Descrição", "Valor", "Data", "Status"])
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)

        # Botões
        btn_layout = QtWidgets.QHBoxLayout()
        self.btn_add = QtWidgets.QPushButton("Adicionar")
        self.btn_edit = QtWidgets.QPushButton("Editar")
        self.btn_del = QtWidgets.QPushButton("Excluir")
        self.btn_pdf = QtWidgets.QPushButton("Gerar PDF")
        btn_layout.addWidget(self.btn_add)
        btn_layout.addWidget(self.btn_edit)
        btn_layout.addWidget(self.btn_del)
        btn_layout.addWidget(self.btn_pdf)
        layout.addLayout(btn_layout)

        # Conectar sinais
        self.btn_add.clicked.connect(self._abrir_form_adicionar)
        self.btn_edit.clicked.connect(self._abrir_form_editar)
        self.btn_del.clicked.connect(self._excluir_os)
        self.btn_pdf.clicked.connect(self._gerar_pdf)
        self.btn_buscar.clicked.connect(lambda: self._carregar_tabela(self.input_busca.text()))
        self.btn_limpar.clicked.connect(lambda: self._carregar_tabela())

    def _carregar_tabela(self, filtro=None):
        rows = listar_todos(self.conn, filtro_cliente=filtro)
        self.table.setRowCount(0)
        for row in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            for c, val in enumerate(row):
                self.table.setItem(r, c, QtWidgets.QTableWidgetItem(str(val)))

    def _obter_selecao(self):
        sel = self.table.selectionModel().selectedRows()
        if not sel:
            return None
        r = sel[0].row()
        return {
            "id": int(self.table.item(r, 0).text()),
            "cliente": self.table.item(r, 1).text(),
            "descricao": self.table.item(r, 2).text(),
            "valor": float(self.table.item(r, 3).text()),
            "data": self.table.item(r, 4).text(),
            "status": self.table.item(r, 5).text()
        }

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
        if not dados["cliente"] or not dados["descricao"] or not dados["valor"]:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Preencha todos os campos obrigatórios.")
            return

        try:
            valor = float(dados["valor"])
        except ValueError:
            QtWidgets.QMessageBox.warning(self, "Erro", "Valor inválido.")
            return

        if dados["id"]:
            atualizar_os(self.conn, dados["id"], dados["cliente"], dados["descricao"], valor, dados["data"], dados["status"])
            QtWidgets.QMessageBox.information(self, "Sucesso", "OS atualizada com sucesso.")
        else:
            inserir_os(self.conn, dados["cliente"], dados["descricao"], valor, dados["data"], dados["status"])
            QtWidgets.QMessageBox.information(self, "Sucesso", "OS adicionada com sucesso.")

        self._carregar_tabela()
        self.tabs.setCurrentIndex(0)

    def _excluir_os(self):
        dados = self._obter_selecao()
        if not dados:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Selecione uma OS para excluir.")
            return
        confirm = QtWidgets.QMessageBox.question(self, "Confirmação", f"Deseja excluir OS ID {dados['id']}?",
                                                 QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
        if confirm == QtWidgets.QMessageBox.Yes:
            excluir_os_db(self.conn, dados["id"])
            self._carregar_tabela()

    def _gerar_pdf(self):
        dados = self._obter_selecao()
        if not dados:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Selecione uma OS para gerar PDF.")
            return
        arquivo = gerar_pdf(dados)
        QtWidgets.QMessageBox.information(self, "PDF Gerado", f"Arquivo salvo como: {arquivo}")
        
# ---------- Execução ----------

def main():
    app = QtWidgets.QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
