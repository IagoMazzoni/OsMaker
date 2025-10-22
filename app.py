import sys
from PyQt5 import QtWidgets, QtGui
from database import listar_os, adicionar_os, atualizar_os, excluir_os
from pdf_generator import gerar_pdf

class OrdemServicoApp(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sistema de Ordens de Serviço")
        self.setGeometry(100, 100, 850, 600)
        self.setStyleSheet("background-color: #f9f9f9;")
        self.layout = QtWidgets.QVBoxLayout()
        self.setLayout(self.layout)

        self._criar_campos()
        self._criar_tabela()
        self._criar_botoes()
        self._carregar_dados()

    def _criar_campos(self):
        form_layout = QtWidgets.QGridLayout()

        self.input_cliente = QtWidgets.QLineEdit()
        self.input_cliente.setPlaceholderText("Nome do cliente")
        self.input_cliente.setStyleSheet("padding: 6px;")

        self.input_descricao = QtWidgets.QLineEdit()
        self.input_descricao.setPlaceholderText("Descrição do serviço")
        self.input_descricao.setStyleSheet("padding: 6px;")

        self.input_valor = QtWidgets.QLineEdit()
        self.input_valor.setPlaceholderText("Valor (R$)")
        self.input_valor.setStyleSheet("padding: 6px;")

        self.input_data = QtWidgets.QLineEdit()
        self.input_data.setPlaceholderText("Data (DD/MM/AAAA)")
        self.input_data.setStyleSheet("padding: 6px;")

        self.input_busca = QtWidgets.QLineEdit()
        self.input_busca.setPlaceholderText("Buscar por cliente...")
        self.input_busca.textChanged.connect(self._filtrar)

        form_layout.addWidget(QtWidgets.QLabel("Cliente:"), 0, 0)
        form_layout.addWidget(self.input_cliente, 0, 1)
        form_layout.addWidget(QtWidgets.QLabel("Descrição:"), 1, 0)
        form_layout.addWidget(self.input_descricao, 1, 1)
        form_layout.addWidget(QtWidgets.QLabel("Valor (R$):"), 2, 0)
        form_layout.addWidget(self.input_valor, 2, 1)
        form_layout.addWidget(QtWidgets.QLabel("Data:"), 3, 0)
        form_layout.addWidget(self.input_data, 3, 1)
        form_layout.addWidget(self.input_busca, 0, 2, 1, 2)

        self.layout.addLayout(form_layout)

    def _criar_tabela(self):
        self.tabela = QtWidgets.QTableWidget()
        self.tabela.setColumnCount(5)
        self.tabela.setHorizontalHeaderLabels(["ID", "Cliente", "Descrição", "Valor (R$)", "Data"])
        self.tabela.horizontalHeader().setStretchLastSection(True)
        self.layout.addWidget(self.tabela)

    def _criar_botoes(self):
        botoes_layout = QtWidgets.QHBoxLayout()

        btn_add = QtWidgets.QPushButton("Adicionar")
        btn_add.clicked.connect(self._adicionar)

        btn_edit = QtWidgets.QPushButton("Editar")
        btn_edit.clicked.connect(self._editar)

        btn_del = QtWidgets.QPushButton("Excluir")
        btn_del.clicked.connect(self._excluir)

        btn_pdf = QtWidgets.QPushButton("Gerar PDF")
        btn_pdf.clicked.connect(self._gerar_pdf)

        for btn in [btn_add, btn_edit, btn_del, btn_pdf]:
            btn.setStyleSheet("padding: 8px 16px; background-color: #0078d7; color: white; border-radius: 6px;")
            botoes_layout.addWidget(btn)

        self.layout.addLayout(botoes_layout)

    def _carregar_dados(self, filtro=None):
        dados = listar_os(filtro)
        self.tabela.setRowCount(0)
        for linha, ordem in enumerate(dados):
            self.tabela.insertRow(linha)
            for coluna, valor in enumerate(ordem):
                self.tabela.setItem(linha, coluna, QtWidgets.QTableWidgetItem(str(valor)))

    def _adicionar(self):
        cliente = self.input_cliente.text()
        descricao = self.input_descricao.text()
        valor = self.input_valor.text()
        data = self.input_data.text()

        if not cliente or not descricao or not valor or not data:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Preencha todos os campos!")
            return

        adicionar_os(cliente, descricao, float(valor), data)
        self._carregar_dados()
        QtWidgets.QMessageBox.information(self, "Sucesso", "Ordem adicionada com sucesso!")

    def _editar(self):
        linha = self.tabela.currentRow()
        if linha < 0:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Selecione uma OS para editar.")
            return

        id_os = int(self.tabela.item(linha, 0).text())
        nova_desc = self.input_descricao.text()
        novo_valor = self.input_valor.text()

        if not nova_desc or not novo_valor:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Preencha a nova descrição e valor.")
            return

        atualizar_os(id_os, nova_desc, float(novo_valor))
        self._carregar_dados()
        QtWidgets.QMessageBox.information(self, "Sucesso", "Ordem atualizada!")

    def _excluir(self):
        linha = self.tabela.currentRow()
        if linha < 0:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Selecione uma OS para excluir.")
            return

        id_os = int(self.tabela.item(linha, 0).text())
        excluir_os(id_os)
        self._carregar_dados()
        QtWidgets.QMessageBox.information(self, "Sucesso", "Ordem excluída!")

    def _gerar_pdf(self):
        linha = self.tabela.currentRow()
        if linha < 0:
            QtWidgets.QMessageBox.warning(self, "Aviso", "Selecione uma OS para gerar PDF.")
            return

        ordem = {
            "id": int(self.tabela.item(linha, 0).text()),
            "cliente": self.tabela.item(linha, 1).text(),
            "descricao": self.tabela.item(linha, 2).text(),
            "valor": float(self.tabela.item(linha, 3).text()),
            "data": self.tabela.item(linha, 4).text()
        }
        arquivo = gerar_pdf(ordem)
        QtWidgets.QMessageBox.information(self, "PDF Gerado", f"Arquivo salvo como: {arquivo}")

    def _filtrar(self):
        texto = self.input_busca.text()
        self._carregar_dados(filtro=texto)

# -------- Executa o app --------
if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    janela = OrdemServicoApp()
    janela.show()
    sys.exit(app.exec_())
