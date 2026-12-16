"""Janelas de cadastro: cliente, veículo, item do catálogo e ordem de serviço."""

from PyQt5 import QtCore, QtWidgets

from .database import STATUS_OS, TIPOS_ITEM
from PyQt5 import QtGui

from .util import (Tabela, campo_data, campo_dinheiro, confirmar, erro, fmt_num, fmt_valor,
                   formatar_documento, formatar_telefone, item, ler_data, marcar, moeda, parse_num,
                   preparar_tabela)

UFS = ["", "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR",
       "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"]


def _botoes(dialog, ok="Salvar"):
    bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
    bb.button(QtWidgets.QDialogButtonBox.Ok).setText(ok)
    marcar(bb.button(QtWidgets.QDialogButtonBox.Ok), primario=True)
    bb.button(QtWidgets.QDialogButtonBox.Cancel).setText("Cancelar")
    bb.accepted.connect(dialog.accept)
    bb.rejected.connect(dialog.reject)
    return bb


def _invalido(widget, msg, parent):
    """Destaca o campo em vermelho, coloca o foco nele e explica o problema."""
    marcar(widget, invalido=True)
    widget.setFocus()
    sinal = getattr(widget, "textEdited", None) or getattr(widget, "currentIndexChanged", None)
    if sinal is not None:
        sinal.connect(lambda *_: marcar(widget, invalido=False))
    erro(parent, msg)


# =====================================================================  CLIENTE
class ClienteDialog(QtWidgets.QDialog):
    def __init__(self, db, cliente_id=None, parent=None, nome=""):
        super().__init__(parent)
        self.db, self.cliente_id = db, cliente_id
        self.setWindowTitle("Editar cliente" if cliente_id else "Novo cliente")
        self.setMinimumWidth(560)
        d = db.obter_cliente(cliente_id) if cliente_id else {"nome": nome}

        self.nome = QtWidgets.QLineEdit(d.get("nome") or "")
        self.cpf = QtWidgets.QLineEdit(d.get("cpf_cnpj") or "")
        self.rg = QtWidgets.QLineEdit(d.get("rg") or "")
        self.tel = QtWidgets.QLineEdit(d.get("telefone") or "")
        self.cel = QtWidgets.QLineEdit(d.get("celular") or "")
        self.email = QtWidgets.QLineEdit(d.get("email") or "")
        self.nasc = campo_data(d.get("nascimento"), permite_vazio=True)
        self.end = QtWidgets.QLineEdit(d.get("endereco") or "")
        self.cidade = QtWidgets.QLineEdit(d.get("cidade") or "")
        self.uf = QtWidgets.QComboBox()
        self.uf.addItems(UFS)
        self.uf.setCurrentText((d.get("uf") or "").upper())
        self.cep = QtWidgets.QLineEdit(d.get("cep") or "")
        self.cep.setInputMask("00000-000;_")
        self.obs = QtWidgets.QPlainTextEdit(d.get("observacoes") or "")
        self.obs.setMaximumHeight(70)
        self.nome.setPlaceholderText("Nome completo ou razão social")
        self.cpf.setPlaceholderText("Só números; a formatação é automática")
        self.cel.setPlaceholderText("(11) 91234-5678")
        # formata ao sair do campo
        self.cpf.editingFinished.connect(lambda: self.cpf.setText(formatar_documento(self.cpf.text())))
        for w in (self.tel, self.cel):
            w.editingFinished.connect(lambda w=w: w.setText(formatar_telefone(w.text())))

        g = QtWidgets.QGridLayout()
        g.addWidget(QtWidgets.QLabel("Nome *"), 0, 0)
        g.addWidget(self.nome, 0, 1, 1, 3)
        g.addWidget(QtWidgets.QLabel("CPF/CNPJ"), 1, 0)
        g.addWidget(self.cpf, 1, 1)
        g.addWidget(QtWidgets.QLabel("RG"), 1, 2)
        g.addWidget(self.rg, 1, 3)
        g.addWidget(QtWidgets.QLabel("Telefone"), 2, 0)
        g.addWidget(self.tel, 2, 1)
        g.addWidget(QtWidgets.QLabel("Celular"), 2, 2)
        g.addWidget(self.cel, 2, 3)
        g.addWidget(QtWidgets.QLabel("E-mail"), 3, 0)
        g.addWidget(self.email, 3, 1)
        g.addWidget(QtWidgets.QLabel("Nascimento"), 3, 2)
        g.addWidget(self.nasc, 3, 3)
        g.addWidget(QtWidgets.QLabel("Endereço"), 4, 0)
        g.addWidget(self.end, 4, 1, 1, 3)
        g.addWidget(QtWidgets.QLabel("Cidade"), 5, 0)
        g.addWidget(self.cidade, 5, 1)
        uf_cep = QtWidgets.QHBoxLayout()
        uf_cep.addWidget(self.uf)
        uf_cep.addWidget(QtWidgets.QLabel("CEP"))
        uf_cep.addWidget(self.cep)
        g.addWidget(QtWidgets.QLabel("UF"), 5, 2)
        g.addLayout(uf_cep, 5, 3)
        g.addWidget(QtWidgets.QLabel("Observações"), 6, 0)
        g.addWidget(self.obs, 6, 1, 1, 3)

        lay = QtWidgets.QVBoxLayout(self)
        lay.addLayout(g)
        lay.addWidget(_botoes(self))

    def accept(self):
        cep = self.cep.text() if self.cep.text().replace("-", "").replace("_", "").strip() else ""
        dados = {
            "nome": self.nome.text(), "cpf_cnpj": self.cpf.text(), "rg": self.rg.text(),
            "telefone": self.tel.text(), "celular": self.cel.text(), "email": self.email.text(),
            "nascimento": ler_data(self.nasc, permite_vazio=True), "endereco": self.end.text(),
            "cidade": self.cidade.text(), "uf": self.uf.currentText(), "cep": cep,
            "observacoes": self.obs.toPlainText(),
        }
        if not dados["nome"].strip():
            return _invalido(self.nome, "Informe o nome do cliente.", self)
        dados["cpf_cnpj"] = formatar_documento(dados["cpf_cnpj"])
        dados["telefone"] = formatar_telefone(dados["telefone"])
        dados["celular"] = formatar_telefone(dados["celular"])
        try:
            self.cliente_id = self.db.salvar_cliente(dados, self.cliente_id)
        except ValueError as e:
            return erro(self, e)
        super().accept()


# =====================================================================  VEÍCULO
class VeiculoDialog(QtWidgets.QDialog):
    def __init__(self, db, veiculo_id=None, cliente_id=None, parent=None):
        super().__init__(parent)
        self.db, self.veiculo_id = db, veiculo_id
        self.setWindowTitle("Editar veículo" if veiculo_id else "Novo veículo")
        self.setMinimumWidth(520)
        d = db.obter_veiculo(veiculo_id) if veiculo_id else {"cliente_id": cliente_id}

        self.cliente = QtWidgets.QComboBox()
        for c in db.listar_clientes():
            self.cliente.addItem(c["nome"], c["id"])
        i = self.cliente.findData(d.get("cliente_id"))
        self.cliente.setCurrentIndex(i if i >= 0 else -1)

        self.placa = QtWidgets.QLineEdit(d.get("placa") or "")
        self.placa.setPlaceholderText("ABC1D23")
        self.placa.textEdited.connect(self._placa_maiuscula)
        self.marca = QtWidgets.QLineEdit(d.get("marca") or "")
        self.modelo = QtWidgets.QLineEdit(d.get("modelo") or "")
        self.tipo = QtWidgets.QComboBox()
        self.tipo.setEditable(True)
        self.tipo.addItems(["", "Carro", "Caminhonete", "Caminhão", "Moto", "Ônibus", "Trator", "Outro"])
        self.tipo.setCurrentText(d.get("tipo") or "")
        self.ano = QtWidgets.QLineEdit(d.get("ano") or "")
        self.cor = QtWidgets.QLineEdit(d.get("cor") or "")
        self.chassi = QtWidgets.QLineEdit(d.get("chassi") or "")
        self.motor = QtWidgets.QLineEdit(d.get("motor") or "")
        self.obs = QtWidgets.QPlainTextEdit(d.get("observacoes") or "")
        self.obs.setMaximumHeight(60)

        f = QtWidgets.QFormLayout()
        f.addRow("Proprietário *", self.cliente)
        f.addRow("Placa", self.placa)
        f.addRow("Marca", self.marca)
        f.addRow("Modelo", self.modelo)
        f.addRow("Tipo", self.tipo)
        f.addRow("Ano", self.ano)
        f.addRow("Cor", self.cor)
        f.addRow("Chassi", self.chassi)
        f.addRow("Motor", self.motor)
        f.addRow("Observações", self.obs)
        lay = QtWidgets.QVBoxLayout(self)
        lay.addLayout(f)
        lay.addWidget(_botoes(self))

    def _placa_maiuscula(self, txt):
        pos = self.placa.cursorPosition()
        self.placa.setText(txt.upper())
        self.placa.setCursorPosition(pos)

    def accept(self):
        if self.cliente.currentData() is None:
            return _invalido(self.cliente, "Escolha o proprietário do veículo.", self)
        dados = {
            "cliente_id": self.cliente.currentData(), "placa": self.placa.text(),
            "marca": self.marca.text().strip(), "modelo": self.modelo.text().strip(),
            "tipo": self.tipo.currentText().strip(), "ano": self.ano.text().strip(),
            "cor": self.cor.text().strip(), "chassi": self.chassi.text().strip().upper(),
            "motor": self.motor.text().strip(), "observacoes": self.obs.toPlainText(),
        }
        if not (dados["placa"].strip() or dados["modelo"]):
            return _invalido(self.placa, "Informe ao menos a placa ou o modelo do veículo.", self)
        try:
            self.veiculo_id = self.db.salvar_veiculo(dados, self.veiculo_id)
        except ValueError as e:
            return _invalido(self.placa, e, self)
        super().accept()


# =====================================================================  ITEM DO CATÁLOGO
class ItemCatalogoDialog(QtWidgets.QDialog):
    def __init__(self, db, item_id=None, tipo="servico", parent=None):
        super().__init__(parent)
        self.db, self.item_id = db, item_id
        self.setWindowTitle("Editar item" if item_id else "Novo produto/serviço")
        self.setMinimumWidth(460)
        d = db.obter_item(item_id) if item_id else {"tipo": tipo, "unidade": "UN", "ativo": 1}

        self.tipo = QtWidgets.QComboBox()
        for k, v in TIPOS_ITEM.items():
            self.tipo.addItem(v, k)
        self.tipo.setCurrentIndex(self.tipo.findData(d.get("tipo")))
        self.codigo = QtWidgets.QLineEdit(d.get("codigo") or "")
        self.descricao = QtWidgets.QLineEdit(d.get("descricao") or "")
        self.unidade = QtWidgets.QComboBox()
        self.unidade.setEditable(True)
        self.unidade.addItems(["UN", "H", "PC", "JG", "KIT", "L", "ML", "KG", "M", "CX"])
        self.unidade.setCurrentText(d.get("unidade") or "UN")
        self.preco = campo_dinheiro(d.get("preco"))
        self.ativo = QtWidgets.QCheckBox("Ativo (aparece na busca ao montar a OS)")
        self.ativo.setChecked(bool(d.get("ativo", 1)))
        self.obs = QtWidgets.QPlainTextEdit(d.get("observacoes") or "")
        self.obs.setMaximumHeight(60)

        f = QtWidgets.QFormLayout()
        f.addRow("Tipo", self.tipo)
        f.addRow("Código", self.codigo)
        f.addRow("Descrição *", self.descricao)
        f.addRow("Unidade", self.unidade)
        f.addRow("Preço", self.preco)
        f.addRow("", self.ativo)
        f.addRow("Observações", self.obs)
        lay = QtWidgets.QVBoxLayout(self)
        lay.addLayout(f)
        lay.addWidget(_botoes(self))

    def accept(self):
        dados = {"tipo": self.tipo.currentData(), "codigo": self.codigo.text().strip(),
                 "descricao": self.descricao.text().strip(), "unidade": self.unidade.currentText().strip(),
                 "preco": self.preco.value(), "ativo": 1 if self.ativo.isChecked() else 0,
                 "observacoes": self.obs.toPlainText()}
        if not dados["descricao"]:
            return _invalido(self.descricao, "Informe a descrição do item.", self)
        try:
            self.item_id = self.db.salvar_item(dados, self.item_id)
        except ValueError as e:
            return erro(self, e)
        super().accept()


class SelecionarItemDialog(QtWidgets.QDialog):
    """Busca no catálogo para incluir na OS."""

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.selecionados = []
        self.setWindowTitle("Adicionar produto/serviço do catálogo")
        self.resize(720, 460)

        self.busca = QtWidgets.QLineEdit()
        self.busca.setPlaceholderText("Buscar por descrição ou código…")
        self.filtro = QtWidgets.QComboBox()
        self.filtro.addItem("Todos", None)
        self.filtro.addItem("Serviços", "servico")
        self.filtro.addItem("Produtos", "produto")
        self.qtd = QtWidgets.QDoubleSpinBox()
        self.qtd.setLocale(QtCore.QLocale(QtCore.QLocale.Portuguese, QtCore.QLocale.Brazil))
        self.qtd.setDecimals(3)
        self.qtd.setRange(0.001, 99999)
        self.qtd.setValue(1)
        self.tabela = Tabela("Nada encontrado no catálogo.\nUse \"Cadastrar novo item\" abaixo.")
        preparar_tabela(self.tabela, ["Tipo", "Código", "Descrição", "Un.", "Preço"], estica=2)
        self.tabela.horizontalHeader().setSortIndicator(2, QtCore.Qt.AscendingOrder)
        self.tabela.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.tabela.setContextMenuPolicy(QtCore.Qt.NoContextMenu)

        topo = QtWidgets.QHBoxLayout()
        topo.addWidget(self.busca, 1)
        topo.addWidget(self.filtro)
        rod = QtWidgets.QHBoxLayout()
        dica = QtWidgets.QLabel("Digite para buscar · ↑↓ escolhe · Enter adiciona · Ctrl+clique marca vários")
        dica.setStyleSheet("color:#777")
        rod.addWidget(QtWidgets.QLabel("Quantidade:"))
        rod.addWidget(self.qtd)
        rod.addStretch(1)
        novo = QtWidgets.QPushButton("Cadastrar novo item…")
        rod.addWidget(novo)
        lay = QtWidgets.QVBoxLayout(self)
        lay.addLayout(topo)
        lay.addWidget(self.tabela)
        lay.addLayout(rod)
        lay.addWidget(dica)
        lay.addWidget(_botoes(self, "Adicionar"))

        self.busca.textChanged.connect(self.carregar)
        self.filtro.currentIndexChanged.connect(self.carregar)
        self.tabela.doubleClicked.connect(self.accept)
        novo.clicked.connect(self._novo)
        self.busca.installEventFilter(self)
        self.carregar()
        self.busca.setFocus()

    def eventFilter(self, obj, ev):
        if obj is self.busca and ev.type() == QtCore.QEvent.KeyPress and ev.key() in (
                QtCore.Qt.Key_Down, QtCore.Qt.Key_Up, QtCore.Qt.Key_PageDown, QtCore.Qt.Key_PageUp):
            QtWidgets.QApplication.sendEvent(self.tabela, QtGui.QKeyEvent(ev.type(), ev.key(), ev.modifiers()))
            return True
        return super().eventFilter(obj, ev)

    def carregar(self):
        itens = self.db.listar_itens(self.filtro.currentData(), self.busca.text(), somente_ativos=True)
        self.tabela.preencher([[item(TIPOS_ITEM[i["tipo"]], i), item(i["codigo"]), item(i["descricao"]),
                                item(i["unidade"]), item(moeda(i["preco"]), alinhar_direita=True,
                                                         ordenar=i["preco"])] for i in itens])
        if itens:
            self.tabela.selectRow(0)

    def _novo(self):
        tipo = self.filtro.currentData() or "servico"
        dlg = ItemCatalogoDialog(self.db, tipo=tipo, parent=self)
        dlg.descricao.setText(self.busca.text())
        if dlg.exec_():
            self.busca.setText(dlg.descricao.text())
            self.carregar()

    def accept(self):
        linhas = sorted({i.row() for i in self.tabela.selectionModel().selectedRows()})
        self.selecionados = [dict(self.tabela.item(r, 0).data(QtCore.Qt.UserRole), quantidade=self.qtd.value())
                             for r in linhas]
        if not self.selecionados:
            return erro(self, "Selecione ao menos um item.")
        super().accept()


# =====================================================================  ORDEM DE SERVIÇO
COL_TIPO, COL_COD, COL_DESC, COL_QTD, COL_UNIT, COL_TOTAL = range(6)


class OrdemDialog(QtWidgets.QDialog):
    """Criação/edição de OS. Após accept(), self.ordem_id e self.gerar_pdf indicam o resultado."""

    def __init__(self, db, ordem_id=None, cliente_id=None, veiculo_id=None, parent=None):
        super().__init__(parent)
        self.db, self.ordem_id = db, ordem_id
        self.gerar_pdf = False
        self._carregando = False
        self._sujo = False
        self.setWindowTitle("Editar ordem de serviço" if ordem_id else "Nova ordem de serviço")
        self.resize(980, 760)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowMaximizeButtonHint)

        o = db.obter_ordem(ordem_id) if ordem_id else {
            "numero": db.proximo_numero(), "status": "Aberta", "cliente_id": cliente_id,
            "veiculo_id": veiculo_id, "itens": [], "desconto": 0}
        if veiculo_id and not cliente_id:
            v = db.obter_veiculo(veiculo_id)
            o["cliente_id"] = v["cliente_id"] if v else None

        # ---- cabeçalho
        self.numero = QtWidgets.QLineEdit(o["numero"])
        self.numero.setMaximumWidth(110)
        self.abertura = campo_data(o.get("data_abertura"))
        self.conclusao = campo_data(o.get("data_conclusao"), permite_vazio=True)
        self.conclusao.setToolTip("Deixe em branco enquanto a OS não estiver concluída")
        self.status = QtWidgets.QComboBox()
        self.status.addItems(STATUS_OS)
        if o.get("status") and self.status.findText(o["status"]) < 0:
            self.status.addItem(o["status"])
        self.status.setCurrentText(o.get("status") or "Aberta")
        self.km = QtWidgets.QLineEdit(o.get("km") or "")
        self.km.setMaximumWidth(110)

        cab = QtWidgets.QHBoxLayout()
        for rot, w in [("Nº OS", self.numero), ("Abertura", self.abertura), ("Conclusão", self.conclusao),
                       ("Status", self.status), ("KM", self.km)]:
            cab.addWidget(QtWidgets.QLabel(rot))
            cab.addWidget(w)
        cab.addStretch(1)

        # ---- cliente / veículo
        self.cliente = QtWidgets.QComboBox()
        self.cliente.setEditable(True)
        self.cliente.setInsertPolicy(QtWidgets.QComboBox.NoInsert)
        self.cliente.completer().setFilterMode(QtCore.Qt.MatchContains)
        self.cliente.completer().setCompletionMode(QtWidgets.QCompleter.PopupCompletion)
        self.veiculo = QtWidgets.QComboBox()
        b_novo_cli = QtWidgets.QPushButton("Novo cliente")
        b_edit_cli = QtWidgets.QPushButton("Editar")
        b_novo_vei = QtWidgets.QPushButton("Novo veículo")
        b_edit_vei = QtWidgets.QPushButton("Editar")
        self.lbl_cliente = QtWidgets.QLabel()
        self.lbl_cliente.setStyleSheet("color:#555")

        gcv = QtWidgets.QGridLayout()
        gcv.addWidget(QtWidgets.QLabel("Cliente *"), 0, 0)
        gcv.addWidget(self.cliente, 0, 1)
        gcv.addWidget(b_novo_cli, 0, 2)
        gcv.addWidget(b_edit_cli, 0, 3)
        gcv.addWidget(self.lbl_cliente, 1, 1, 1, 3)
        gcv.addWidget(QtWidgets.QLabel("Veículo"), 2, 0)
        gcv.addWidget(self.veiculo, 2, 1)
        gcv.addWidget(b_novo_vei, 2, 2)
        gcv.addWidget(b_edit_vei, 2, 3)
        gcv.setColumnStretch(1, 1)
        box_cv = QtWidgets.QGroupBox("Cliente e veículo")
        box_cv.setLayout(gcv)

        self.defeito = QtWidgets.QPlainTextEdit(o.get("defeito_relatado") or "")
        self.defeito.setPlaceholderText("O que o cliente relatou / o que foi solicitado")
        self.defeito.setMaximumHeight(60)

        # ---- itens
        self.tabela = QtWidgets.QTableWidget(0, 6)
        self.tabela.setHorizontalHeaderLabels(["Tipo", "Código", "Descrição", "Qtd", "Vl. unit. (R$)",
                                               "Total (R$)"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        # um clique (ou começar a digitar) já edita a célula
        self.tabela.setEditTriggers(QtWidgets.QAbstractItemView.AllEditTriggers)
        h = self.tabela.horizontalHeader()
        h.setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
        h.setSectionResizeMode(COL_DESC, QtWidgets.QHeaderView.Stretch)
        self.tabela.itemChanged.connect(self._item_alterado)

        b_cat = QtWidgets.QPushButton("➕ Do catálogo…  (Ins)")
        marcar(b_cat, primario=True)
        b_serv = QtWidgets.QPushButton("Serviço avulso")
        b_prod = QtWidgets.QPushButton("Produto avulso")
        b_rem = QtWidgets.QPushButton("Remover item  (Del)")
        bi = QtWidgets.QHBoxLayout()
        for b in (b_cat, b_serv, b_prod, b_rem):
            bi.addWidget(b)
        bi.addStretch(1)
        dica = QtWidgets.QLabel("Clique na célula para editar · Tab passa para a próxima")
        dica.setStyleSheet("color:#777")
        bi.addWidget(dica)

        box_itens = QtWidgets.QGroupBox("Serviços e produtos")
        li = QtWidgets.QVBoxLayout(box_itens)
        li.addLayout(bi)
        li.addWidget(self.tabela)

        # ---- totais
        self.desconto = campo_dinheiro(o.get("desconto"))
        self.desconto.valueChanged.connect(self._recalcular)
        self.lbl_serv = QtWidgets.QLabel()
        self.lbl_prod = QtWidgets.QLabel()
        self.lbl_total = QtWidgets.QLabel()
        self.lbl_total.setStyleSheet("font-weight:bold; font-size:15px")
        tot = QtWidgets.QHBoxLayout()
        tot.addWidget(self.lbl_serv)
        tot.addSpacing(20)
        tot.addWidget(self.lbl_prod)
        tot.addSpacing(20)
        tot.addWidget(QtWidgets.QLabel("Desconto:"))
        tot.addWidget(self.desconto)
        tot.addStretch(1)
        tot.addWidget(self.lbl_total)

        self.obs = QtWidgets.QPlainTextEdit(o.get("observacoes") or "")
        self.obs.setPlaceholderText("Observações (saem no PDF)")
        self.obs.setMaximumHeight(60)

        # ---- botões
        bb = QtWidgets.QHBoxLayout()
        b_salvar = QtWidgets.QPushButton("Salvar  (Ctrl+S)")
        b_pdf = QtWidgets.QPushButton("Salvar e gerar PDF  (Ctrl+P)")
        b_canc = QtWidgets.QPushButton("Cancelar  (Esc)")
        marcar(b_salvar, primario=True)
        for b in (b_salvar, b_pdf, b_canc):
            b.setAutoDefault(False)  # Enter não fecha a janela sem querer
        bb.addStretch(1)
        bb.addWidget(b_salvar)
        bb.addWidget(b_pdf)
        bb.addWidget(b_canc)

        lay = QtWidgets.QVBoxLayout(self)
        lay.addLayout(cab)
        lay.addWidget(box_cv)
        lay.addWidget(QtWidgets.QLabel("Defeito relatado / solicitação do cliente"))
        lay.addWidget(self.defeito)
        lay.addWidget(box_itens, 1)
        lay.addLayout(tot)
        lay.addWidget(self.obs)
        lay.addLayout(bb)

        # ---- sinais
        self.cliente.currentIndexChanged.connect(self._cliente_mudou)
        self.status.currentTextChanged.connect(self._status_mudou)
        b_novo_cli.clicked.connect(self._novo_cliente)
        b_edit_cli.clicked.connect(self._editar_cliente)
        b_novo_vei.clicked.connect(self._novo_veiculo)
        b_edit_vei.clicked.connect(self._editar_veiculo)
        b_cat.clicked.connect(self._do_catalogo)
        b_serv.clicked.connect(lambda: self._add_linha({"tipo": "servico", "descricao": "", "quantidade": 1,
                                                        "valor_unitario": 0}, editar=True))
        b_prod.clicked.connect(lambda: self._add_linha({"tipo": "produto", "descricao": "", "quantidade": 1,
                                                        "valor_unitario": 0}, editar=True))
        b_rem.clicked.connect(self._remover)
        b_salvar.clicked.connect(self.accept)
        b_pdf.clicked.connect(self._salvar_pdf)
        b_canc.clicked.connect(self.reject)

        # atalhos
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+S"), self, self.accept)
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+P"), self, self._salvar_pdf)
        QtWidgets.QShortcut(QtGui.QKeySequence("Insert"), self, self._do_catalogo)
        sc_del = QtWidgets.QShortcut(QtGui.QKeySequence("Delete"), self.tabela, self._remover)
        sc_del.setContext(QtCore.Qt.WidgetShortcut)

        self._carregar_clientes(o.get("cliente_id"))
        self._carregar_veiculos(o.get("veiculo_id"))
        for i in o.get("itens", []):
            self._add_linha(i)
        self._recalcular()

        # qualquer alteração marca a OS como "não salva" (para avisar ao fechar)
        for w in (self.numero, self.km):
            w.textEdited.connect(self._marcar_sujo)
        for w in (self.defeito, self.obs):
            w.textChanged.connect(self._marcar_sujo)
        for w in (self.abertura, self.conclusao):
            w.dateChanged.connect(self._marcar_sujo)
        for w in (self.status, self.cliente, self.veiculo):
            w.currentIndexChanged.connect(self._marcar_sujo)
        self.desconto.valueChanged.connect(self._marcar_sujo)
        self.tabela.itemChanged.connect(self._marcar_sujo)
        self.tabela.model().rowsInserted.connect(self._marcar_sujo)
        self.tabela.model().rowsRemoved.connect(self._marcar_sujo)
        self._sujo = False
        if not ordem_id and not o.get("cliente_id"):
            self.cliente.setFocus()
        else:
            self.defeito.setFocus()

    def _marcar_sujo(self, *_):
        if not self._carregando:
            self._sujo = True
            if not self.windowTitle().endswith("*"):
                self.setWindowTitle(self.windowTitle() + " *")

    def reject(self):
        if self._sujo:
            r = QtWidgets.QMessageBox.question(
                self, "Alterações não salvas", "Esta OS tem alterações que não foram salvas.\n\nDeseja salvar?",
                QtWidgets.QMessageBox.Save | QtWidgets.QMessageBox.Discard | QtWidgets.QMessageBox.Cancel,
                QtWidgets.QMessageBox.Save)
            if r == QtWidgets.QMessageBox.Cancel:
                return
            if r == QtWidgets.QMessageBox.Save:
                return self.accept()
        super().reject()

    def _status_mudou(self, st):
        # ao concluir/entregar, preenche a data de conclusão se estiver vazia
        if st in ("Concluída", "Entregue") and not ler_data(self.conclusao, permite_vazio=True):
            self.conclusao.setDate(QtCore.QDate.currentDate())

    # ---------------- cliente/veículo
    def _carregar_clientes(self, selecionar=None):
        self.cliente.blockSignals(True)
        self.cliente.clear()
        for c in self.db.listar_clientes():
            extra = " · ".join(x for x in [c.get("cpf_cnpj"), c.get("placas")] if x)
            self.cliente.addItem(f"{c['nome']}" + (f"  ({extra})" if extra else ""), c["id"])
        idx = self.cliente.findData(selecionar) if selecionar else -1
        self.cliente.setCurrentIndex(idx)
        if idx < 0:
            self.cliente.setEditText("")
        self.cliente.blockSignals(False)
        self._atualizar_info_cliente()

    def _carregar_veiculos(self, selecionar=None):
        self.veiculo.clear()
        self.veiculo.addItem("(sem veículo)", None)
        cid = self.cliente.currentData()
        if cid:
            for v in self.db.listar_veiculos(cid):
                desc = " ".join(x for x in [v.get("placa"), "-", v.get("marca"), v.get("modelo"), v.get("ano")]
                                if x)
                self.veiculo.addItem(desc, v["id"])
        idx = self.veiculo.findData(selecionar) if selecionar else -1
        if idx < 0 and self.veiculo.count() == 2:
            idx = 1  # cliente com um único veículo: já seleciona
        self.veiculo.setCurrentIndex(max(idx, 0))

    def _atualizar_info_cliente(self):
        c = self.db.obter_cliente(self.cliente.currentData()) if self.cliente.currentData() else None
        if c:
            self.lbl_cliente.setText(" · ".join(x for x in [c.get("telefone"), c.get("celular"), c.get("endereco"),
                                                            c.get("cidade")] if x))
        else:
            self.lbl_cliente.setText("")

    def _cliente_mudou(self):
        self._atualizar_info_cliente()
        self._carregar_veiculos()

    def _novo_cliente(self):
        dlg = ClienteDialog(self.db, parent=self)
        if dlg.exec_():
            self._carregar_clientes(dlg.cliente_id)
            self._carregar_veiculos()

    def _editar_cliente(self):
        if not self.cliente.currentData():
            return erro(self, "Selecione um cliente.")
        dlg = ClienteDialog(self.db, self.cliente.currentData(), parent=self)
        if dlg.exec_():
            vid = self.veiculo.currentData()
            self._carregar_clientes(dlg.cliente_id)
            self._carregar_veiculos(vid)

    def _novo_veiculo(self):
        if not self.cliente.currentData():
            return erro(self, "Selecione ou cadastre o cliente antes do veículo.")
        dlg = VeiculoDialog(self.db, cliente_id=self.cliente.currentData(), parent=self)
        if dlg.exec_():
            self._carregar_veiculos(dlg.veiculo_id)

    def _editar_veiculo(self):
        if not self.veiculo.currentData():
            return erro(self, "Selecione um veículo.")
        dlg = VeiculoDialog(self.db, self.veiculo.currentData(), parent=self)
        if dlg.exec_():
            self._carregar_clientes(self.db.obter_veiculo(dlg.veiculo_id)["cliente_id"])
            self._carregar_veiculos(dlg.veiculo_id)

    # ---------------- itens
    def _add_linha(self, i, editar=False):
        self._carregando = True
        r = self.tabela.rowCount()
        self.tabela.insertRow(r)
        t = QtWidgets.QTableWidgetItem(TIPOS_ITEM[i["tipo"]])
        t.setFlags(t.flags() & ~QtCore.Qt.ItemIsEditable)
        t.setData(QtCore.Qt.UserRole, {"tipo": i["tipo"], "item_id": i.get("item_id")})
        self.tabela.setItem(r, COL_TIPO, t)
        self.tabela.setItem(r, COL_COD, QtWidgets.QTableWidgetItem(i.get("codigo") or ""))
        self.tabela.setItem(r, COL_DESC, QtWidgets.QTableWidgetItem(i.get("descricao") or ""))
        q = QtWidgets.QTableWidgetItem(fmt_num(i.get("quantidade", 1)))
        q.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        self.tabela.setItem(r, COL_QTD, q)
        u = QtWidgets.QTableWidgetItem(fmt_valor(i.get("valor_unitario", 0)))
        u.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        self.tabela.setItem(r, COL_UNIT, u)
        self.tabela.setItem(r, COL_TOTAL, item("", alinhar_direita=True))
        self._carregando = False
        self._recalcular()
        if editar:
            self.tabela.setCurrentCell(r, COL_DESC)
            self.tabela.editItem(self.tabela.item(r, COL_DESC))

    def _do_catalogo(self):
        dlg = SelecionarItemDialog(self.db, self)
        if dlg.exec_():
            for i in dlg.selecionados:
                self._add_linha({"tipo": i["tipo"], "item_id": i["id"], "codigo": i["codigo"],
                                 "descricao": i["descricao"], "quantidade": i["quantidade"],
                                 "valor_unitario": i["preco"]})

    def _remover(self):
        linhas = sorted({i.row() for i in self.tabela.selectionModel().selectedRows()}, reverse=True)
        if not linhas and self.tabela.currentRow() >= 0:
            linhas = [self.tabela.currentRow()]
        for r in linhas:
            self.tabela.removeRow(r)
        self._recalcular()

    def _item_alterado(self, it):
        if self._carregando:
            return
        if it.column() == COL_DESC and it.text().strip():
            self._carregando = True
            it.setBackground(QtGui.QBrush())
            self._carregando = False
        if it.column() in (COL_QTD, COL_UNIT):
            self._carregando = True
            v = parse_num(it.text(), 1 if it.column() == COL_QTD else 0)
            it.setText(fmt_num(v) if it.column() == COL_QTD else fmt_valor(v))
            self._carregando = False
            self._recalcular()

    def _itens(self):
        itens = []
        for r in range(self.tabela.rowCount()):
            meta = self.tabela.item(r, COL_TIPO).data(QtCore.Qt.UserRole)
            itens.append({
                "tipo": meta["tipo"], "item_id": meta.get("item_id"),
                "codigo": self.tabela.item(r, COL_COD).text().strip(),
                "descricao": self.tabela.item(r, COL_DESC).text().strip(),
                "quantidade": parse_num(self.tabela.item(r, COL_QTD).text(), 0),
                "valor_unitario": parse_num(self.tabela.item(r, COL_UNIT).text(), 0),
            })
        return itens

    def _recalcular(self):
        if self._carregando:
            return
        self._carregando = True
        for r in range(self.tabela.rowCount()):
            q = parse_num(self.tabela.item(r, COL_QTD).text(), 0)
            u = parse_num(self.tabela.item(r, COL_UNIT).text(), 0)
            self.tabela.item(r, COL_TOTAL).setText(fmt_valor(q * u))
        self._carregando = False
        s, p, t = self.db.calcular_totais(self._itens(), self.desconto.value())
        self.lbl_serv.setText(f"Serviços: {moeda(s)}")
        self.lbl_prod.setText(f"Produtos: {moeda(p)}")
        self.lbl_total.setText(f"TOTAL: {moeda(t)}")

    # ---------------- salvar
    def _salvar_pdf(self):
        self.gerar_pdf = True
        self.accept()

    def accept(self):
        digitado = self.cliente.currentText().strip()
        if not self.cliente.currentData() or digitado != self.cliente.itemText(self.cliente.currentIndex()):
            queria_pdf, self.gerar_pdf = self.gerar_pdf, False
            achados = [i for i in range(self.cliente.count())
                       if digitado.lower() in self.cliente.itemText(i).lower()]
            if digitado and len(achados) == 1:
                self.cliente.setCurrentIndex(achados[0])  # só um cliente combina: usa ele
                self.gerar_pdf = queria_pdf
                return self.accept()
            if digitado and not achados:
                if confirmar(self, f"O cliente \"{digitado}\" não está cadastrado.\n\nCadastrar agora?"):
                    dlg = ClienteDialog(self.db, parent=self, nome=digitado)
                    if dlg.exec_():
                        self._carregar_clientes(dlg.cliente_id)
                        self._carregar_veiculos()
                return
            return _invalido(self.cliente.lineEdit(), "Escolha o cliente da OS na lista "
                                                      "(digite parte do nome para buscar).", self)
        itens = self._itens()
        vazios = [r for r, i in enumerate(itens) if not i["descricao"]]
        if vazios:
            self.gerar_pdf = False
            for r in vazios:
                self.tabela.item(r, COL_DESC).setBackground(QtGui.QColor("#fbdada"))
            self.tabela.setCurrentCell(vazios[0], COL_DESC)
            self.tabela.editItem(self.tabela.item(vazios[0], COL_DESC))
            return erro(self, "Há itens sem descrição (destacados em vermelho). Preencha ou remova-os.")
        dados = {
            "numero": self.numero.text(), "cliente_id": self.cliente.currentData(),
            "veiculo_id": self.veiculo.currentData(), "data_abertura": ler_data(self.abertura),
            "data_conclusao": ler_data(self.conclusao, permite_vazio=True), "status": self.status.currentText(),
            "km": self.km.text().strip(), "defeito_relatado": self.defeito.toPlainText().strip(),
            "observacoes": self.obs.toPlainText().strip(), "desconto": self.desconto.value(),
        }
        try:
            self.ordem_id = self.db.salvar_ordem(dados, itens, self.ordem_id)
        except ValueError as e:
            self.gerar_pdf = False
            if "número" in str(e):
                return _invalido(self.numero, e, self)
            return erro(self, e)
        self._sujo = False
        super().accept()
