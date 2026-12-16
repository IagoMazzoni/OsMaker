"""Janela principal com as abas do sistema."""

from datetime import datetime
from pathlib import Path

from PyQt5 import QtCore, QtGui, QtWidgets

from . import __version__
from . import atalho, atualizacao
from .ui_atualizacao import GerenciadorAtualizacao
from .database import STATUS_OS, TIPOS_ITEM
from .dialogs import ClienteDialog, ItemCatalogoDialog, OrdemDialog, VeiculoDialog
from .pdf_generator import gerar_pdf, nome_pdf
from .util import (CORES_STATUS, STATUS_PENDENTES, Tabela, abrir_arquivo, acao, botao, campo_data,
                   confirmar, data_br, erro, id_selecionado, item, ler_data, ligar_selecao, moeda,
                   pasta_pdf_padrao, preparar_tabela)


class AcoesOS:
    """Ações de OS compartilhadas entre abas (abrir, PDF, excluir)."""

    def __init__(self, janela):
        self.janela = janela
        self.db = janela.db

    def nova(self, cliente_id=None, veiculo_id=None):
        dlg = OrdemDialog(self.db, cliente_id=cliente_id, veiculo_id=veiculo_id, parent=self.janela)
        if dlg.exec_():
            self._pos_salvar(dlg)

    def editar(self, ordem_id):
        if not ordem_id:
            return
        dlg = OrdemDialog(self.db, ordem_id=ordem_id, parent=self.janela)
        if dlg.exec_():
            self._pos_salvar(dlg)

    def _pos_salvar(self, dlg):
        self.janela.atualizar_tudo(ordem_id=dlg.ordem_id)
        numero = self.db.obter_ordem(dlg.ordem_id)["numero"]
        self.janela.statusBar().showMessage(f"OS Nº {numero} salva.", 5000)
        if dlg.gerar_pdf:
            self.pdf(dlg.ordem_id)

    def pdf(self, ordem_id):
        if not ordem_id:
            return
        ordem = self.db.obter_ordem(ordem_id)
        cfg = self.db.get_config()
        pasta = Path(cfg.get("pdf_pasta") or pasta_pdf_padrao())
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            caminho = gerar_pdf(ordem, cfg, pasta / nome_pdf(ordem))
        except PermissionError:
            return erro(self.janela, "Não foi possível gravar o PDF. Ele pode estar aberto em outro programa; "
                                     "feche-o e tente de novo.")
        except Exception as e:  # noqa: BLE001
            return erro(self.janela, f"Erro ao gerar o PDF:\n{e}")
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self.janela.statusBar().showMessage(f"PDF salvo em {caminho}", 8000)
        abrir_arquivo(caminho)

    def excluir(self, ordem_id):
        if not ordem_id:
            return
        o = self.db.obter_ordem(ordem_id)
        if confirmar(self.janela, f"Excluir definitivamente a OS Nº {o['numero']} de {o['cliente'].get('nome')}?\n\n"
                                  "Essa ação não pode ser desfeita. Se a OS só não vai ser feita, "
                                  "prefira mudar o status para 'Cancelada'."):
            self.db.excluir_ordem(ordem_id)
            self.janela.atualizar_tudo()
            self.janela.statusBar().showMessage(f"OS Nº {o['numero']} excluída.", 5000)


def linhas_ordens(ordens, mostrar_cliente=True):
    linhas = []
    for o in ordens:
        vei = " ".join(x for x in [o.get("placa"), o.get("modelo")] if x)
        st = item(o["status"], ordenar=STATUS_OS.index(o["status"]) if o["status"] in STATUS_OS else 99)
        fundo, texto = CORES_STATUS.get(o["status"], (None, None))
        if fundo:
            st.setBackground(QtGui.QColor(fundo))
            st.setForeground(QtGui.QColor(texto))
        cols = [item(o["numero"], o["id"], ordenar=(len(o["numero"]), o["numero"])),
                item(data_br(o["data_abertura"]), ordenar=(o["data_abertura"] or "", o["id"]))]
        if mostrar_cliente:
            cols.append(item(o["cliente_nome"]))
        cols += [item(vei), st, item(moeda(o["total_geral"]), alinhar_direita=True, ordenar=o["total_geral"])]
        linhas.append(cols)
    return linhas


def cabecalho_ordens(tabela, mostrar_cliente=True):
    cab = ["Nº", "Abertura", "Cliente", "Veículo", "Status", "Total"]
    if not mostrar_cliente:
        cab.remove("Cliente")
    preparar_tabela(tabela, cab, estica=2)
    tabela.horizontalHeader().setSortIndicator(1, QtCore.Qt.DescendingOrder)


# =====================================================================  ABA ORDENS
class AbaOrdens(QtWidgets.QWidget):
    FILTROS = [("Todas", None), ("Em aberto (pendentes)", "pendentes")] + [(s, s) for s in STATUS_OS]

    def __init__(self, janela):
        super().__init__()
        self.db, self.acoes = janela.db, janela.acoes

        self.busca = QtWidgets.QLineEdit()
        self.busca.setPlaceholderText("Buscar por nº, cliente, placa, modelo ou defeito…   (Ctrl+F)")
        self.busca.setClearButtonEnabled(True)
        self.status = QtWidgets.QComboBox()
        for rot, val in self.FILTROS:
            self.status.addItem(rot, val)
        self.usar_periodo = QtWidgets.QCheckBox("Período:")
        self.de = campo_data()
        self.de.setDate(QtCore.QDate.currentDate().addMonths(-1))
        self.ate = campo_data()
        self.de.setEnabled(False)
        self.ate.setEnabled(False)

        filtros = QtWidgets.QHBoxLayout()
        filtros.addWidget(self.busca, 1)
        filtros.addWidget(self.status)
        filtros.addWidget(self.usar_periodo)
        filtros.addWidget(self.de)
        filtros.addWidget(QtWidgets.QLabel("até"))
        filtros.addWidget(self.ate)

        # contadores clicáveis por status (visão geral do dia)
        self.chips = QtWidgets.QHBoxLayout()
        self.botoes_chip = {}
        for s in STATUS_PENDENTES:
            b = QtWidgets.QPushButton()
            b.setFlat(True)
            b.setCursor(QtCore.Qt.PointingHandCursor)
            fundo, texto = CORES_STATUS[s]
            b.setStyleSheet(f"QPushButton {{ background:{fundo}; color:{texto}; border-radius:10px; "
                            f"padding:3px 10px; font-weight:bold; }}")
            b.setToolTip(f"Mostrar só as OS com status '{s}'")
            b.clicked.connect(lambda _=False, s=s: self.status.setCurrentIndex(self.status.findData(s)))
            self.botoes_chip[s] = b
            self.chips.addWidget(b)
        self.chips.addStretch(1)

        self.tabela = Tabela("Nenhuma ordem de serviço encontrada.\n\n"
                             "Use \"Nova OS\" (Ctrl+N) para criar a primeira, ou limpe a busca e os filtros.")
        cabecalho_ordens(self.tabela)
        self.lbl = QtWidgets.QLabel()

        # Ctrl+N é global (janela); aqui a ação só mostra o atalho no botão e entra no menu do botão direito
        self.a_nova = acao(self, "Nova OS", lambda: self.acoes.nova(), "Ctrl+N")
        self.tabela.addAction(acao(self, "Nova OS", lambda: self.acoes.nova()))
        self.a_abrir = acao(self, "Abrir / editar", self._abrir, "Return", self.tabela, True)
        self.a_pdf = acao(self, "Gerar PDF", lambda: self.acoes.pdf(self._id()), "Ctrl+P", self.tabela, True)
        self.a_excluir = acao(self, "Excluir", lambda: self.acoes.excluir(self._id()), "Delete", self.tabela, True)
        ligar_selecao(self.tabela, [self.a_abrir, self.a_pdf, self.a_excluir])

        bts = QtWidgets.QHBoxLayout()
        bts.addWidget(botao(self.a_nova, primario=True))
        bts.addWidget(botao(self.a_abrir))
        bts.addWidget(botao(self.a_pdf))
        bts.addWidget(botao(self.a_excluir, perigo=True))
        bts.addStretch(1)
        bts.addWidget(self.lbl)

        lay = QtWidgets.QVBoxLayout(self)
        lay.addLayout(filtros)
        lay.addLayout(self.chips)
        lay.addWidget(self.tabela)
        lay.addLayout(bts)

        self.busca.textChanged.connect(lambda: self.atualizar())
        self.status.currentIndexChanged.connect(lambda: self.atualizar())
        self.usar_periodo.toggled.connect(self._periodo)
        self.de.dateChanged.connect(lambda: self.atualizar())
        self.ate.dateChanged.connect(lambda: self.atualizar())
        self.tabela.doubleClicked.connect(self._abrir)
        # setas na busca navegam na lista; Enter abre
        self.busca.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if obj is self.busca and ev.type() == QtCore.QEvent.KeyPress:
            if ev.key() in (QtCore.Qt.Key_Down, QtCore.Qt.Key_Up):
                self.tabela.setFocus()
                if not self.tabela.selectionModel().selectedRows() and self.tabela.rowCount():
                    self.tabela.selectRow(0)
                return True
            if ev.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter) and self.tabela.rowCount():
                if not self._id():
                    self.tabela.selectRow(0)
                self._abrir()
                return True
        return super().eventFilter(obj, ev)

    def _id(self):
        return id_selecionado(self.tabela)

    def _abrir(self):
        self.acoes.editar(self._id())

    def _periodo(self, on):
        self.de.setEnabled(on)
        self.ate.setEnabled(on)
        self.atualizar()

    def focar_busca(self):
        self.busca.setFocus()
        self.busca.selectAll()

    def atualizar(self, ordem_id=None):
        per = self.usar_periodo.isChecked()
        filtro = self.status.currentData()
        ordens = self.db.listar_ordens(self.busca.text(), None if filtro == "pendentes" else filtro,
                                       ler_data(self.de) if per else None, ler_data(self.ate) if per else None)
        if filtro == "pendentes":
            ordens = [o for o in ordens if o["status"] in STATUS_PENDENTES]
        self.tabela.preencher(linhas_ordens(ordens), ordem_id or self._id())
        total = sum(o["total_geral"] for o in ordens)
        self.lbl.setText(f"{len(ordens)} OS · soma {moeda(total)}")

        contagem = {s: 0 for s in STATUS_PENDENTES}
        for o in self.db.listar_ordens():
            if o["status"] in contagem:
                contagem[o["status"]] += 1
        for s, b in self.botoes_chip.items():
            b.setText(f"{s}: {contagem[s]}")
            b.setVisible(contagem[s] > 0)


# =====================================================================  ABA CLIENTES E VEÍCULOS
class AbaClientes(QtWidgets.QWidget):
    def __init__(self, janela):
        super().__init__()
        self.db, self.acoes = janela.db, janela.acoes

        # ---- clientes
        self.busca = QtWidgets.QLineEdit()
        self.busca.setPlaceholderText("Buscar por nome, CPF/CNPJ, telefone ou placa…   (Ctrl+F)")
        self.busca.setClearButtonEnabled(True)
        self.t_cli = Tabela("Nenhum cliente encontrado.\n\nUse \"Novo cliente\" para cadastrar.")
        preparar_tabela(self.t_cli, ["Nome", "CPF/CNPJ", "Telefone/Celular", "Placas", "OS"])
        self.t_cli.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Interactive)
        self.t_cli.setColumnWidth(0, 230)
        self.t_cli.horizontalHeader().setSortIndicator(0, QtCore.Qt.AscendingOrder)

        self.a_cn = acao(self, "Novo cliente", self._novo_cliente, "Ctrl+Shift+N", self.t_cli)
        self.a_ce = acao(self, "Editar cliente", self._editar_cliente, "Return", self.t_cli, True)
        self.a_cx = acao(self, "Excluir cliente", self._excluir_cliente, "Delete", self.t_cli, True)
        self.a_cos = acao(self, "Nova OS para este cliente", self._nova_os, None, self.t_cli, True)
        ligar_selecao(self.t_cli, [self.a_ce, self.a_cx, self.a_cos])
        bc = QtWidgets.QHBoxLayout()
        bc.addWidget(botao(self.a_cn, primario=True))
        bc.addWidget(botao(self.a_ce))
        bc.addWidget(botao(self.a_cx, perigo=True))
        bc.addStretch(1)
        w_cli = QtWidgets.QGroupBox("Clientes")
        lc = QtWidgets.QVBoxLayout(w_cli)
        lc.addWidget(self.busca)
        lc.addWidget(self.t_cli)
        lc.addLayout(bc)

        # ---- veículos
        self.t_vei = Tabela("Selecione um cliente para ver os veículos dele.")
        preparar_tabela(self.t_vei, ["Placa", "Marca", "Modelo", "Ano", "Tipo", "OS"], estica=2)
        self.a_vn = acao(self, "Novo veículo", self._novo_veiculo, None, self.t_vei)
        self.a_ve = acao(self, "Editar veículo", self._editar_veiculo, "Return", self.t_vei, True)
        self.a_vx = acao(self, "Excluir veículo", self._excluir_veiculo, "Delete", self.t_vei, True)
        self.a_vos = acao(self, "Nova OS para este veículo", self._nova_os, None, self.t_vei, True)
        ligar_selecao(self.t_vei, [self.a_ve, self.a_vx, self.a_vos])
        bv = QtWidgets.QHBoxLayout()
        bv.addWidget(botao(self.a_vn))
        bv.addWidget(botao(self.a_ve))
        bv.addWidget(botao(self.a_vx, perigo=True))
        bv.addStretch(1)
        self.w_vei = QtWidgets.QGroupBox("Veículos do cliente")
        lv = QtWidgets.QVBoxLayout(self.w_vei)
        lv.addWidget(self.t_vei)
        lv.addLayout(bv)

        # ---- histórico
        self.t_os = Tabela("Nenhuma OS para este cliente/veículo ainda.")
        cabecalho_ordens(self.t_os, mostrar_cliente=False)
        self.a_on = acao(self, "Nova OS", self._nova_os, None, self.t_os)
        self.a_oa = acao(self, "Abrir OS", lambda: self.acoes.editar(id_selecionado(self.t_os)), "Return",
                         self.t_os, True)
        self.a_op = acao(self, "Gerar PDF", lambda: self.acoes.pdf(id_selecionado(self.t_os)), "Ctrl+P",
                         self.t_os, True)
        self.a_todas = acao(self, "Ver todas do cliente", self.t_vei.clearSelection)
        ligar_selecao(self.t_os, [self.a_oa, self.a_op])
        bo = QtWidgets.QHBoxLayout()
        self.b_on = botao(self.a_on, primario=True)
        bo.addWidget(self.b_on)
        bo.addWidget(botao(self.a_oa))
        bo.addWidget(botao(self.a_op))
        self.b_todas = botao(self.a_todas)
        bo.addWidget(self.b_todas)
        bo.addStretch(1)
        self.w_os = QtWidgets.QGroupBox("Histórico de ordens de serviço")
        lo = QtWidgets.QVBoxLayout(self.w_os)
        lo.addWidget(self.t_os)
        lo.addLayout(bo)

        dir_split = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        dir_split.addWidget(self.w_vei)
        dir_split.addWidget(self.w_os)
        split = QtWidgets.QSplitter()
        split.addWidget(w_cli)
        split.addWidget(dir_split)
        split.setSizes([500, 600])
        lay = QtWidgets.QVBoxLayout(self)
        lay.addWidget(split)

        self.busca.textChanged.connect(lambda: self.atualizar())
        self.t_cli.itemSelectionChanged.connect(lambda: self._cliente_sel())
        self.t_vei.itemSelectionChanged.connect(self._carregar_os)
        self.t_cli.doubleClicked.connect(self._editar_cliente)
        self.t_vei.doubleClicked.connect(self._editar_veiculo)
        self.t_os.doubleClicked.connect(lambda: self.acoes.editar(id_selecionado(self.t_os)))

    def _cid(self):
        return id_selecionado(self.t_cli)

    def focar_busca(self):
        self.busca.setFocus()
        self.busca.selectAll()

    def atualizar(self, selecionar=None, **_):
        selecionar = selecionar or self._cid()
        clientes = self.db.listar_clientes(self.busca.text())
        linhas = [[item(c["nome"], c["id"]), item(c["cpf_cnpj"]),
                   item(" / ".join(x for x in [c["telefone"], c["celular"]] if x)), item(c["placas"]),
                   item(c["qtd_ordens"], alinhar_direita=True, ordenar=c["qtd_ordens"])] for c in clientes]
        self.t_cli.preencher(linhas, selecionar)
        if not self._cid() and self.t_cli.rowCount():
            self.t_cli.selectRow(0)

    def _cliente_sel(self, selecionar_vei=None):
        cid = self._cid()
        c = self.db.obter_cliente(cid) if cid else None
        self.w_vei.setTitle(f"Veículos de {c['nome']}" if c else "Veículos do cliente")
        self.a_vn.setEnabled(bool(cid))
        self.a_on.setEnabled(bool(cid))
        self.t_vei.texto_vazio = ("Este cliente ainda não tem veículos.\nUse \"Novo veículo\" para cadastrar."
                                  if cid else "Selecione um cliente para ver os veículos dele.")
        veic = self.db.listar_veiculos(cid) if cid else []
        linhas = [[item(v["placa"], v["id"]), item(v["marca"]), item(v["modelo"]), item(v["ano"]),
                   item(v["tipo"]), item(v["qtd_ordens"], alinhar_direita=True, ordenar=v["qtd_ordens"])]
                  for v in veic]
        self.t_vei.blockSignals(True)
        self.t_vei.preencher(linhas, selecionar_vei)
        self.t_vei.blockSignals(False)
        self._carregar_os()

    def _carregar_os(self):
        cid, vid = self._cid(), id_selecionado(self.t_vei)
        if vid:
            v = self.db.obter_veiculo(vid)
            self.w_os.setTitle(f"Histórico de OS do veículo {v.get('placa') or v.get('modelo')}")
            self.a_on.setText("Nova OS para este veículo")
        else:
            c = self.db.obter_cliente(cid) if cid else None
            self.w_os.setTitle(f"Histórico de OS de {c['nome']}" if c else "Histórico de ordens de serviço")
            self.a_on.setText("Nova OS")
        self.b_todas.setVisible(bool(vid))
        self.b_on.setText(self.a_on.text())
        ordens = self.db.listar_ordens(cliente_id=cid, veiculo_id=vid) if cid else []
        self.t_os.preencher(linhas_ordens(ordens, mostrar_cliente=False))

    def _nova_os(self):
        self.acoes.nova(self._cid(), id_selecionado(self.t_vei))

    def _novo_cliente(self):
        dlg = ClienteDialog(self.db, parent=self)
        if dlg.exec_():
            self.busca.clear()
            self.atualizar(dlg.cliente_id)
            if QtWidgets.QMessageBox.question(
                    self, "Cliente salvo", "Cliente cadastrado. Deseja cadastrar o veículo dele agora?",
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No) == QtWidgets.QMessageBox.Yes:
                self._novo_veiculo()

    def _editar_cliente(self):
        if not self._cid():
            return
        dlg = ClienteDialog(self.db, self._cid(), parent=self)
        if dlg.exec_():
            self.atualizar(dlg.cliente_id)

    def _excluir_cliente(self):
        cid = self._cid()
        if not cid:
            return
        c = self.db.obter_cliente(cid)
        if confirmar(self, f"Excluir o cliente {c['nome']} e seus veículos?"):
            try:
                self.db.excluir_cliente(cid)
            except ValueError as e:
                return erro(self, e)
            self.atualizar()

    def _novo_veiculo(self):
        if not self._cid():
            return
        dlg = VeiculoDialog(self.db, cliente_id=self._cid(), parent=self)
        if dlg.exec_():
            self.atualizar()
            self._cliente_sel(dlg.veiculo_id)

    def _editar_veiculo(self):
        vid = id_selecionado(self.t_vei)
        if not vid:
            return
        dlg = VeiculoDialog(self.db, vid, parent=self)
        if dlg.exec_():
            self.atualizar(self.db.obter_veiculo(vid)["cliente_id"])
            self._cliente_sel(vid)

    def _excluir_veiculo(self):
        vid = id_selecionado(self.t_vei)
        if not vid:
            return
        if confirmar(self, "Excluir este veículo?"):
            try:
                self.db.excluir_veiculo(vid)
            except ValueError as e:
                return erro(self, e)
            self.atualizar()


# =====================================================================  ABA CATÁLOGO
class AbaCatalogo(QtWidgets.QWidget):
    def __init__(self, janela):
        super().__init__()
        self.db = janela.db
        self.busca = QtWidgets.QLineEdit()
        self.busca.setPlaceholderText("Buscar por descrição ou código…   (Ctrl+F)")
        self.busca.setClearButtonEnabled(True)
        self.tipo = QtWidgets.QComboBox()
        self.tipo.addItem("Serviços e produtos", None)
        self.tipo.addItem("Somente serviços", "servico")
        self.tipo.addItem("Somente produtos", "produto")
        self.inativos = QtWidgets.QCheckBox("Mostrar inativos")
        f = QtWidgets.QHBoxLayout()
        f.addWidget(self.busca, 1)
        f.addWidget(self.tipo)
        f.addWidget(self.inativos)
        self.tabela = Tabela("Nenhum item no catálogo.\n\nCadastre os serviços e peças mais usados para montar "
                             "as OS mais rápido.")
        preparar_tabela(self.tabela, ["Tipo", "Código", "Descrição", "Un.", "Preço", "Ativo"], estica=2)
        self.tabela.horizontalHeader().setSortIndicator(2, QtCore.Qt.AscendingOrder)

        self.a_n = acao(self, "Novo item", self._novo, None, self.tabela)
        self.a_e = acao(self, "Editar", self._editar, "Return", self.tabela, True)
        self.a_x = acao(self, "Excluir", self._excluir, "Delete", self.tabela, True)
        ligar_selecao(self.tabela, [self.a_e, self.a_x])
        b = QtWidgets.QHBoxLayout()
        b.addWidget(botao(self.a_n, primario=True))
        b.addWidget(botao(self.a_e))
        b.addWidget(botao(self.a_x, perigo=True))
        b.addStretch(1)
        lay = QtWidgets.QVBoxLayout(self)
        lay.addLayout(f)
        lay.addWidget(self.tabela)
        lay.addLayout(b)

        self.busca.textChanged.connect(lambda: self.atualizar())
        self.tipo.currentIndexChanged.connect(lambda: self.atualizar())
        self.inativos.toggled.connect(lambda: self.atualizar())
        self.tabela.doubleClicked.connect(self._editar)

    def focar_busca(self):
        self.busca.setFocus()
        self.busca.selectAll()

    def atualizar(self, selecionar=None, **_):
        itens = self.db.listar_itens(self.tipo.currentData(), self.busca.text(),
                                     somente_ativos=not self.inativos.isChecked())
        linhas = []
        for i in itens:
            cols = [item(TIPOS_ITEM[i["tipo"]], i["id"]), item(i["codigo"]), item(i["descricao"]),
                    item(i["unidade"]), item(moeda(i["preco"]), alinhar_direita=True, ordenar=i["preco"]),
                    item("Sim" if i["ativo"] else "Não")]
            if not i["ativo"]:
                for c in cols:
                    c.setForeground(QtGui.QColor("#999999"))
            linhas.append(cols)
        self.tabela.preencher(linhas, selecionar or id_selecionado(self.tabela))

    def _novo(self):
        dlg = ItemCatalogoDialog(self.db, tipo=self.tipo.currentData() or "servico", parent=self)
        if dlg.exec_():
            self.atualizar(dlg.item_id)

    def _editar(self):
        iid = id_selecionado(self.tabela)
        if iid and ItemCatalogoDialog(self.db, iid, parent=self).exec_():
            self.atualizar(iid)

    def _excluir(self):
        iid = id_selecionado(self.tabela)
        if not iid:
            return
        i = self.db.obter_item(iid)
        if confirmar(self, f"Excluir \"{i['descricao']}\" do catálogo?\n\n"
                           "As OS já feitas não são alteradas. Se preferir só esconder, edite e desmarque 'Ativo'."):
            self.db.excluir_item(iid)
            self.atualizar()


# =====================================================================  ABA CONFIGURAÇÕES
class AbaConfig(QtWidgets.QWidget):
    CAMPOS = [("oficina_nome", "Nome da oficina"), ("oficina_cnpj", "CNPJ"), ("oficina_endereco", "Endereço"),
              ("oficina_cidade", "Cidade / UF"), ("oficina_telefone", "Telefone"), ("oficina_email", "E-mail"),
              ("assinatura_oficina", "Assinatura (oficina)"), ("assinatura_cliente", "Assinatura (cliente)")]

    def __init__(self, janela):
        super().__init__()
        self.db, self.janela = janela.db, janela
        self.campos = {k: QtWidgets.QLineEdit() for k, _ in self.CAMPOS}
        self.rodape = QtWidgets.QPlainTextEdit()
        self.rodape.setMaximumHeight(70)
        self.pasta = QtWidgets.QLineEdit()
        self.pasta.setPlaceholderText(str(pasta_pdf_padrao()))
        b_pasta = QtWidgets.QPushButton("Escolher…")
        lp = QtWidgets.QHBoxLayout()
        lp.addWidget(self.pasta)
        lp.addWidget(b_pasta)

        f = QtWidgets.QFormLayout()
        for k, rot in self.CAMPOS:
            f.addRow(rot, self.campos[k])
        f.addRow("Texto no rodapé do PDF", self.rodape)
        f.addRow("Pasta dos PDFs", lp)
        self.b_salvar = QtWidgets.QPushButton("Salvar configurações")
        self.b_salvar.setEnabled(False)
        box = QtWidgets.QGroupBox("Dados que aparecem no PDF")
        lb = QtWidgets.QVBoxLayout(box)
        lb.addLayout(f)
        lb.addWidget(self.b_salvar, 0, QtCore.Qt.AlignRight)

        # tamanho da letra (acessibilidade)
        self.fonte = QtWidgets.QSpinBox()
        self.fonte.setRange(8, 20)
        self.fonte.setSuffix(" pt")
        self.fonte.setValue(janela.tamanho_fonte())
        ba = QtWidgets.QGroupBox("Aparência")
        la = QtWidgets.QHBoxLayout(ba)
        la.addWidget(QtWidgets.QLabel("Tamanho da letra:"))
        la.addWidget(self.fonte)
        la.addWidget(QtWidgets.QLabel("(atalhos: Ctrl + e Ctrl − em qualquer tela)"))
        la.addStretch(1)

        self.lbl_db = QtWidgets.QLabel()
        self.lbl_db.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        b_backup = QtWidgets.QPushButton("Fazer cópia de segurança…")
        b_abrir_pasta = QtWidgets.QPushButton("Abrir pasta dos PDFs")
        self.lbl_backup = QtWidgets.QLabel()
        bk = QtWidgets.QGroupBox("Banco de dados e backup")
        lk = QtWidgets.QVBoxLayout(bk)
        lk.addWidget(self.lbl_db)
        lk.addWidget(self.lbl_backup)
        hb = QtWidgets.QHBoxLayout()
        hb.addWidget(b_backup)
        hb.addWidget(b_abrir_pasta)
        hb.addStretch(1)
        lk.addLayout(hb)

        # atualizações
        self.auto_atualizar = QtWidgets.QCheckBox("Procurar nova versão ao abrir o sistema "
                                                  "(usa a internet só para isso; sem internet nada acontece)")
        b_verificar = QtWidgets.QPushButton("Procurar atualização agora")
        b_arquivo = QtWidgets.QPushButton("Atualizar a partir de arquivo (pendrive)…")
        bu = QtWidgets.QGroupBox(f"Atualizações — versão instalada: {__version__}")
        lu = QtWidgets.QVBoxLayout(bu)
        lu.addWidget(self.auto_atualizar)
        hu = QtWidgets.QHBoxLayout()
        hu.addWidget(b_verificar)
        hu.addWidget(b_arquivo)
        hu.addStretch(1)
        lu.addLayout(hu)

        lay = QtWidgets.QVBoxLayout(self)
        lay.addWidget(box)
        lay.addWidget(ba)
        lay.addWidget(bk)
        lay.addWidget(bu)
        lay.addStretch(1)

        b_atalho = QtWidgets.QPushButton("Criar atalho na área de trabalho e no Menu Iniciar")
        b_atalho.setVisible(atalho.disponivel())
        hu2 = QtWidgets.QHBoxLayout()
        hu2.addWidget(b_atalho)
        hu2.addStretch(1)
        lu.addLayout(hu2)
        b_atalho.clicked.connect(lambda: janela.criar_atalho(avisar=True))
        b_verificar.clicked.connect(lambda: janela.atualizador.verificar(manual=True))
        b_arquivo.clicked.connect(lambda: janela.atualizador.atualizar_de_arquivo())
        self.auto_atualizar.toggled.connect(
            lambda on: self.db.set_config({"verificar_atualizacoes": "1" if on else "0"}))

        b_pasta.clicked.connect(self._escolher_pasta)
        self.b_salvar.clicked.connect(self._salvar)
        b_backup.clicked.connect(self._backup)
        b_abrir_pasta.clicked.connect(self._abrir_pasta)
        self.fonte.valueChanged.connect(janela.definir_fonte)
        for w in self.campos.values():
            w.textEdited.connect(lambda: self.b_salvar.setEnabled(True))
        self.rodape.textChanged.connect(lambda: self.b_salvar.setEnabled(True))
        self.pasta.textChanged.connect(lambda: self.b_salvar.setEnabled(True))

    def focar_busca(self):
        self.campos["oficina_nome"].setFocus()

    def atualizar(self, **_):
        cfg = self.db.get_config()
        for k, w in self.campos.items():
            w.setText(cfg.get(k, ""))
        for w, v in ((self.rodape, cfg.get("pdf_texto_rodape", "")),):
            w.blockSignals(True)
            w.setPlainText(v)
            w.blockSignals(False)
        self.pasta.blockSignals(True)
        self.pasta.setText(cfg.get("pdf_pasta", ""))
        self.pasta.blockSignals(False)
        self.b_salvar.setEnabled(False)
        self.auto_atualizar.blockSignals(True)
        self.auto_atualizar.setChecked(cfg.get("verificar_atualizacoes", "1") != "0")
        self.auto_atualizar.blockSignals(False)
        r = self.db.resumo()
        self.lbl_db.setText(f"Arquivo do banco: {self.db.caminho}\n"
                            f"{r['clientes']} clientes · {r['veiculos']} veículos · {r['ordens']} OS "
                            f"({r['abertas']} em aberto)")
        ultimo = cfg.get("ultimo_backup")
        if ultimo:
            quando = datetime.fromisoformat(ultimo)
            dias = (datetime.now() - quando).days
            txt = f"Último backup: {quando:%d/%m/%Y %H:%M}"
            if dias >= 7:
                txt += f"  (há {dias} dias, recomendamos fazer um novo)"
                self.lbl_backup.setStyleSheet("color:#9b1c1c; font-weight:bold")
            else:
                self.lbl_backup.setStyleSheet("color:#1b6630")
        else:
            txt = "Nenhum backup feito ainda. Recomendado: copiar para um pendrive ou HD externo toda semana."
            self.lbl_backup.setStyleSheet("color:#9b1c1c; font-weight:bold")
        self.lbl_backup.setText(txt)

    def _escolher_pasta(self):
        p = QtWidgets.QFileDialog.getExistingDirectory(self, "Pasta para salvar os PDFs",
                                                       self.pasta.text() or str(pasta_pdf_padrao()))
        if p:
            self.pasta.setText(p)

    def _salvar(self):
        valores = {k: w.text().strip() for k, w in self.campos.items()}
        valores["pdf_texto_rodape"] = self.rodape.toPlainText().strip()
        valores["pdf_pasta"] = self.pasta.text().strip()
        self.db.set_config(valores)
        self.b_salvar.setEnabled(False)
        self.janela.statusBar().showMessage("Configurações salvas.", 4000)

    def _backup(self):
        nome = f"osmaker_backup_{datetime.now():%Y-%m-%d_%H%M}.db"
        destino, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Salvar cópia de segurança",
                                                           str(Path.home() / nome), "Banco SQLite (*.db)")
        if destino:
            try:
                self.db.backup(destino)
            except Exception as e:  # noqa: BLE001
                return erro(self, f"Falha no backup:\n{e}")
            self.db.set_config({"ultimo_backup": datetime.now().isoformat(timespec="seconds")})
            self.atualizar()
            QtWidgets.QMessageBox.information(self, "Backup", f"Cópia salva em:\n{destino}")

    def _abrir_pasta(self):
        p = Path(self.db.get_config().get("pdf_pasta") or pasta_pdf_padrao())
        p.mkdir(parents=True, exist_ok=True)
        abrir_arquivo(p)


# =====================================================================  JANELA
class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.config_local = QtCore.QSettings("OsMaker", "OsMaker")
        self.acoes = AcoesOS(self)
        self.atualizador = GerenciadorAtualizacao(self)
        self.setWindowTitle(f"OsMaker {__version__} — Ordens de Serviço")
        self.resize(1200, 760)

        self.abas = QtWidgets.QTabWidget()
        self.aba_os = AbaOrdens(self)
        self.aba_cli = AbaClientes(self)
        self.aba_cat = AbaCatalogo(self)
        self.aba_cfg = AbaConfig(self)
        self.abas.addTab(self.aba_os, "Ordens de serviço  (F1)")
        self.abas.addTab(self.aba_cli, "Clientes e veículos  (F2)")
        self.abas.addTab(self.aba_cat, "Produtos e serviços  (F3)")
        rolagem = QtWidgets.QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QtWidgets.QFrame.NoFrame)
        rolagem.setWidget(self.aba_cfg)
        rolagem.focar_busca = self.aba_cfg.focar_busca
        self.abas.addTab(rolagem, "Configurações  (F4)")
        self.setCentralWidget(self.abas)

        # atalhos globais
        for i, tecla in enumerate(["F1", "F2", "F3", "F4"]):
            QtWidgets.QShortcut(QtGui.QKeySequence(tecla), self, lambda i=i: self._ir_aba(i))
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+F"), self, lambda: self.abas.currentWidget().focar_busca())
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+N"), self, lambda: self.acoes.nova())
        QtWidgets.QShortcut(QtGui.QKeySequence("F5"), self, lambda: self.atualizar_tudo())
        for seq, passo in (("Ctrl++", 1), ("Ctrl+=", 1), ("Ctrl+-", -1)):
            QtWidgets.QShortcut(QtGui.QKeySequence(seq), self,
                                lambda p=passo: self.definir_fonte(self.tamanho_fonte() + p))

        geo = self.config_local.value("geometria")
        if geo is not None:
            self.restoreGeometry(geo)
        self.abas.setCurrentIndex(int(self.config_local.value("aba", 0)))
        self.atualizar_tudo()

        dica = QtWidgets.QLabel("Ctrl+N nova OS · Ctrl+F buscar · Enter abrir · Ctrl+P PDF · "
                                "F1–F4 abas · botão direito: mais opções")
        dica.setStyleSheet("color:#777; padding-right:6px")
        self.statusBar().addPermanentWidget(dica)
        if self.db.get_config().get("oficina_nome") in ("", "Minha Oficina"):
            self.statusBar().showMessage("Dica: preencha os dados da oficina em Configurações (F4) "
                                         "para aparecerem no PDF.", 15000)

        if atualizacao.limpar_versao_antiga():
            atalho.renovar_icone_do_exe()  # Explorer às vezes guarda o ícone antigo do .exe
        if atalho.disponivel():
            QtCore.QTimer.singleShot(800, self._oferecer_atalho)
        if atualizacao.empacotado() and self.db.get_config().get("verificar_atualizacoes", "1") != "0":
            # espera a janela aparecer; a consulta roda em segundo plano e não trava nada
            QtCore.QTimer.singleShot(2000, lambda: self.atualizador.verificar())

    def _oferecer_atalho(self):
        """Pergunta uma única vez se deve criar o atalho com a logo."""
        cfg = self.db.get_config()
        if cfg.get("atalho_perguntado") == "1":
            return
        self.db.set_config({"atalho_perguntado": "1"})
        try:
            if atalho.existem():
                return
        except Exception:  # noqa: BLE001
            return
        r = QtWidgets.QMessageBox.question(
            self, "Atalho do OsMaker",
            "Deseja criar um atalho do OsMaker, com a logo, na área de trabalho e no Menu Iniciar?\n\n"
            "Se mudar de ideia, há um botão para isso em Configurações (F4).",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.Yes)
        if r == QtWidgets.QMessageBox.Yes:
            self.criar_atalho()

    def criar_atalho(self, avisar=False):
        try:
            criados = atalho.criar()
        except Exception as e:  # noqa: BLE001
            return erro(self, f"Não foi possível criar o atalho:\n{e}")
        if not criados:
            return erro(self, "O Windows não permitiu criar o atalho.")
        self.statusBar().showMessage("Atalho do OsMaker criado na área de trabalho e no Menu Iniciar.", 6000)
        if avisar:
            QtWidgets.QMessageBox.information(self, "Atalho criado",
                                              "Atalho criado em:\n" + "\n".join(str(p) for p in criados))

    def _ir_aba(self, i):
        self.abas.setCurrentIndex(i)
        self.abas.currentWidget().focar_busca()

    def tamanho_fonte(self):
        return QtWidgets.QApplication.font().pointSize()

    def definir_fonte(self, pt):
        pt = max(8, min(20, int(pt)))
        f = QtWidgets.QApplication.font()
        if f.pointSize() == pt:
            return
        f.setPointSize(pt)
        QtWidgets.QApplication.setFont(f)
        self.config_local.setValue("fonte", pt)
        self.aba_cfg.fonte.blockSignals(True)
        self.aba_cfg.fonte.setValue(pt)
        self.aba_cfg.fonte.blockSignals(False)
        self.statusBar().showMessage(f"Tamanho da letra: {pt} pt", 2000)

    def atualizar_tudo(self, ordem_id=None):
        self.aba_os.atualizar(ordem_id)
        self.aba_cli.atualizar()
        self.aba_cat.atualizar()
        self.aba_cfg.atualizar()

    def closeEvent(self, e):
        self.config_local.setValue("geometria", self.saveGeometry())
        self.config_local.setValue("aba", self.abas.currentIndex())
        super().closeEvent(e)
