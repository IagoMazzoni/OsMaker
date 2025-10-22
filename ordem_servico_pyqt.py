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
    nome_arquivo = f"OrdemServico_{ordem['id']}_{ordem['cliente'].replace(' ', '_')}.pdf"
    c = canvas.Canvas(nome_arquivo, pagesize=A4)

    largura, altura = A4
    margem = 50

    c.setFont("Helvetica-Bold", 18)
    c.drawString(margem, altura - margem, "ORDEM DE SERVI\u00c7O")

    c.setFont("Helvetica", 11)
    linha = altura - margem - 40
    espacamento = 18

    c.drawString(margem, linha, f"ID: {ordem['id']}")
    linha -= espacamento
    c.drawString(margem, linha, f"Cliente: {ordem['cliente']}")
    linha -= espacamento
    c.drawString(margem, linha, f"Data: {ordem['data']}")
    linha -= espacamento
    c.drawString(margem, linha, f"Status: {ordem.get('status', 'Aberta')}")
    linha -= espacamento
    c.drawString(margem, linha, f"Valor: R$ {float(ordem['valor']):.2f}")

    linha -= espacamento * 2
    c.setFont("Helvetica-Bold", 12)
    c.drawString(margem, linha, "Descricao do Servi\u00e7o:")
    linha -= espacamento
    c.setFont("Helvetica", 11)

    # quebra de linha simples para descricao
    descricao = ordem['descricao']
    max_chars_por_linha = 90
    while descricao:
        trecho = descricao[:max_chars_por_linha]
        # tenta quebrar em espa\u00e7o
        if len(descricao) > max_chars_por_linha:
            idx = trecho.rfind(' ')
            if idx != -1:
                trecho = descricao[:idx]
        c.drawString(margem, linha, trecho)
        descricao = descricao[len(trecho):].lstrip()
        linha -= espacamento
        if linha < margem + 80:
            c.showPage()
            linha = altura - margem

    # assinaturas
    linha -= espacamento
    c.line(margem, linha, margem + 250, linha)
    c.drawString(margem, linha - 15, "Assinatura do T\u00e9cnico")

    c.line(margem + 300, linha, margem + 550, linha)
    c.drawString(margem + 300, linha - 15, "Assinatura do Cliente")

    c.save()
    return nome_arquivo


# ---------- PyQt5 UI ----------

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sistema de Ordens de Servi\u00e7o - PyQt5")
        self.resize(1000, 600)

        self.conn = conectar()

        self._criar_widgets()
        self._conectar_sinais()
        self._carregar_tabela()

    def _criar_widgets(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)

        layout = QtWidgets.QVBoxLayout(central)

        # --- painel superior: formulario + botoes ---
        top = QtWidgets.QWidget()
        top_layout = QtWidgets.QGridLayout(top)

        lbl_cliente = QtWidgets.QLabel("Cliente:")
        self.input_cliente = QtWidgets.QLineEdit()

        lbl_descricao = QtWidgets.QLabel("Descri\u00e7\u00e3o:")
        self.input_descricao = QtWidgets.QPlainTextEdit()
        self.input_descricao.setFixedHeight(80)

        lbl_valor = QtWidgets.QLabel("Valor (R$):")
        self.input_valor = QtWidgets.QLineEdit()
        self.input_valor.setValidator(QtGui.QDoubleValidator(0.0, 9999999.99, 2))

        lbl_data = QtWidgets.QLabel("Data:")
        self.input_data = QtWidgets.QDateEdit(QtCore.QDate.currentDate())
        self.input_data.setCalendarPopup(True)
        self.input_data.setDisplayFormat("yyyy-MM-dd")

        lbl_status = QtWidgets.QLabel("Status:")
        self.input_status = QtWidgets.QComboBox()
        self.input_status.addItems(["Aberta", "Em Andamento", "Conclu\u00edda", "Cancelada"])

        top_layout.addWidget(lbl_cliente, 0, 0)
        top_layout.addWidget(self.input_cliente, 0, 1)
        top_layout.addWidget(lbl_descricao, 1, 0)
        top_layout.addWidget(self.input_descricao, 1, 1, 1, 3)
        top_layout.addWidget(lbl_valor, 0, 2)
        top_layout.addWidget(self.input_valor, 0, 3)
        top_layout.addWidget(lbl_data, 0, 4)
        top_layout.addWidget(self.input_data, 0, 5)
        top_layout.addWidget(lbl_status, 0, 6)
        top_layout.addWidget(self.input_status, 0, 7)

        # botoes
        self.btn_adicionar = QtWidgets.QPushButton("Adicionar")
        self.btn_editar = QtWidgets.QPushButton("Editar Selecionada")
        self.btn_excluir = QtWidgets.QPushButton("Excluir Selecionada")
        self.btn_gerar_pdf = QtWidgets.QPushButton("Gerar PDF")
        self.btn_limpar = QtWidgets.QPushButton("Limpar Campos")

        top_layout.addWidget(self.btn_adicionar, 2, 1)
        top_layout.addWidget(self.btn_editar, 2, 2)
        top_layout.addWidget(self.btn_excluir, 2, 3)
        top_layout.addWidget(self.btn_gerar_pdf, 2, 4)
        top_layout.addWidget(self.btn_limpar, 2, 5)

        layout.addWidget(top)

        # --- painel de busca e filtros ---
        filtro_widget = QtWidgets.QWidget()
        filtro_layout = QtWidgets.QHBoxLayout(filtro_widget)
        self.input_busca = QtWidgets.QLineEdit()
        self.input_busca.setPlaceholderText("Buscar por cliente...")
        self.btn_buscar = QtWidgets.QPushButton("Buscar")
        self.btn_limpar_filtro = QtWidgets.QPushButton("Limpar Filtro")

        filtro_layout.addWidget(self.input_busca)
        filtro_layout.addWidget(self.btn_buscar)
        filtro_layout.addWidget(self.btn_limpar_filtro)

        filtro_layout.addStretch()

        lbl_periodo = QtWidgets.QLabel("Per\u00edodo:")
        self.data_inicio = QtWidgets.QDateEdit()
        self.data_inicio.setCalendarPopup(True)
        self.data_inicio.setDisplayFormat("yyyy-MM-dd")
        self.data_inicio.setDate(QtCore.QDate.currentDate().addMonths(-1))

        self.data_fim = QtWidgets.QDateEdit()
        self.data_fim.setCalendarPopup(True)
        self.data_fim.setDisplayFormat("yyyy-MM-dd")
        self.data_fim.setDate(QtCore.QDate.currentDate())

        filtro_layout.addWidget(lbl_periodo)
        filtro_layout.addWidget(self.data_inicio)
        filtro_layout.addWidget(self.data_fim)

        layout.addWidget(filtro_widget)

        # --- tabela ---
        self.table = QtWidgets.QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["ID", "Cliente", "Descri\u00e7\u00e3o", "Valor (R$)", "Data", "Status"])
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)

        layout.addWidget(self.table)

        # status bar
        self.status = QtWidgets.QStatusBar()
        self.setStatusBar(self.status)

    def _conectar_sinais(self):
        self.btn_adicionar.clicked.connect(self.adicionar_os)
        self.btn_editar.clicked.connect(self.editar_os)
        self.btn_excluir.clicked.connect(self.excluir_os)
        self.btn_gerar_pdf.clicked.connect(self.gerar_pdf_os)
        self.btn_limpar.clicked.connect(self.limpar_campos)
        self.btn_buscar.clicked.connect(self.aplicar_filtro)
        self.btn_limpar_filtro.clicked.connect(self.limpar_filtro)
        self.table.itemSelectionChanged.connect(self._preencher_campos_com_selecao)

    def _carregar_tabela(self, filtro_cliente=None, inicio=None, fim=None):
        rows = listar_todos(self.conn, filtro_cliente=filtro_cliente, data_inicio=inicio, data_fim=fim)
        self.table.setRowCount(0)
        for row in rows:
            linha = self.table.rowCount()
            self.table.insertRow(linha)
            for col, val in enumerate(row):
                item = QtWidgets.QTableWidgetItem(str(val))
                # alinhamento pra valor
                if col == 3:
                    item.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(linha, col, item)
        self.status.showMessage(f"{len(rows)} ordens carregadas")

    def limpar_campos(self):
        self.input_cliente.clear()
        self.input_descricao.clear()
        self.input_valor.clear()
        self.input_data.setDate(QtCore.QDate.currentDate())
        self.input_status.setCurrentIndex(0)
        self.table.clearSelection()

    def adicionar_os(self):
        cliente = self.input_cliente.text().strip()
        descricao = self.input_descricao.toPlainText().strip()
        valor_text = self.input_valor.text().strip()
        data = self.input_data.date().toString("yyyy-MM-dd")
        status = self.input_status.currentText()

        if not cliente or not descricao or not valor_text:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Preencha cliente, descri\u00e7\u00e3o e valor.")
            return

        try:
            valor = float(valor_text)
        except ValueError:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Valor inv\u00e1lido.")
            return

        os_id = inserir_os(self.conn, cliente, descricao, valor, data, status)
        self._carregar_tabela()
        self.limpar_campos()
        QtWidgets.QMessageBox.information(self, "Sucesso", f"Ordem inserida com ID {os_id}")

    def _obter_selecao(self):
        selecionadas = self.table.selectionModel().selectedRows()
        if not selecionadas:
            return None
        row = selecionadas[0].row()
        os_id = int(self.table.item(row, 0).text())
        cliente = self.table.item(row, 1).text()
        descricao = self.table.item(row, 2).text()
        valor = float(self.table.item(row, 3).text())
        data = self.table.item(row, 4).text()
        status = self.table.item(row, 5).text()
        return {
            "row": row,
            "id": os_id,
            "cliente": cliente,
            "descricao": descricao,
            "valor": valor,
            "data": data,
            "status": status,
        }

    def _preencher_campos_com_selecao(self):
        sel = self._obter_selecao()
        if not sel:
            return
        self.input_cliente.setText(sel['cliente'])
        self.input_descricao.setPlainText(sel['descricao'])
        self.input_valor.setText(f"{sel['valor']:.2f}")
        try:
            qdate = QtCore.QDate.fromString(sel['data'], "yyyy-MM-dd")
            if qdate.isValid():
                self.input_data.setDate(qdate)
        except Exception:
            pass
        idx = self.input_status.findText(sel['status'])
        if idx >= 0:
            self.input_status.setCurrentIndex(idx)

    def editar_os(self):
        sel = self._obter_selecao()
        if not sel:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Selecione uma OS para editar.")
            return

        cliente = self.input_cliente.text().strip()
        descricao = self.input_descricao.toPlainText().strip()
        valor_text = self.input_valor.text().strip()
        data = self.input_data.date().toString("yyyy-MM-dd")
        status = self.input_status.currentText()

        if not cliente or not descricao or not valor_text:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Preencha cliente, descri\u00e7\u00e3o e valor.")
            return

        try:
            valor = float(valor_text)
        except ValueError:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Valor inv\u00e1lido.")
            return

        atualizar_os(self.conn, sel['id'], cliente, descricao, valor, data, status)
        self._carregar_tabela()
        QtWidgets.QMessageBox.information(self, "Sucesso", "Ordem atualizada.")

    def excluir_os(self):
        sel = self._obter_selecao()
        if not sel:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Selecione uma OS para excluir.")
            return
        confirma = QtWidgets.QMessageBox.question(
            self,
            "Confirma\u00e7\u00e3o",
            f"Deseja realmente excluir a ordem ID {sel['id']}?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
        )
        if confirma == QtWidgets.QMessageBox.Yes:
            excluir_os_db(self.conn, sel['id'])
            self._carregar_tabela()
            self.limpar_campos()
            QtWidgets.QMessageBox.information(self, "Sucesso", "Ordem exclu\u00edda.")

    def gerar_pdf_os(self):
        sel = self._obter_selecao()
        if not sel:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Selecione uma OS para gerar PDF.")
            return
        ordem = {
            "id": sel['id'],
            "cliente": sel['cliente'],
            "descricao": sel['descricao'],
            "valor": sel['valor'],
            "data": sel['data'],
            "status": sel['status'],
        }
        arquivo = gerar_pdf(ordem)
        QtWidgets.QMessageBox.information(self, "PDF Gerado", f"Arquivo salvo como: {arquivo}")

    def aplicar_filtro(self):
        cliente = self.input_busca.text().strip()
        inicio = self.data_inicio.date().toString("yyyy-MM-dd")
        fim = self.data_fim.date().toString("yyyy-MM-dd")
        # se campos estao vazios, envia None
        if cliente == "":
            cliente = None
        self._carregar_tabela(filtro_cliente=cliente, inicio=inicio, fim=fim)

    def limpar_filtro(self):
        self.input_busca.clear()
        self.data_inicio.setDate(QtCore.QDate.currentDate().addMonths(-1))
        self.data_fim.setDate(QtCore.QDate.currentDate())
        self._carregar_tabela()


# ---------- Execucao ----------

def main():
    app = QtWidgets.QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
