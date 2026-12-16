"""Janela principal com as abas do sistema."""

from datetime import datetime
from pathlib import Path

from PyQt5 import QtCore, QtWidgets

from . import __version__
from .database import STATUS_OS, TIPOS_ITEM
from .dialogs import ClienteDialog, ItemCatalogoDialog, OrdemDialog, VeiculoDialog
from .pdf_generator import gerar_pdf, nome_pdf
from .util import (abrir_arquivo, campo_data, confirmar, data_br, erro, id_selecionado, item, ler_data,
                   moeda, pasta_pdf_padrao, preparar_tabela)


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
            return erro(self.janela, "Selecione uma ordem de serviço.")
        dlg = OrdemDialog(self.db, ordem_id=ordem_id, parent=self.janela)
        if dlg.exec_():
            self._pos_salvar(dlg)

    def _pos_salvar(self, dlg):
        self.janela.atualizar_tudo()
        self.janela.statusBar().showMessage("Ordem de serviço salva.", 4000)
        if dlg.gerar_pdf:
            self.pdf(dlg.ordem_id)

    def pdf(self, ordem_id):
        if not ordem_id:
            return erro(self.janela, "Selecione uma ordem de serviço.")
        ordem = self.db.obter_ordem(ordem_id)
        cfg = self.db.get_config()
        pasta = Path(cfg.get("pdf_pasta") or pasta_pdf_padrao())
        try:
            caminho = gerar_pdf(ordem, cfg, pasta / nome_pdf(ordem))
        except PermissionError:
            return erro(self.janela, "Não foi possível gravar o PDF. Ele pode estar aberto em outro programa; "
                                     "feche-o e tente de novo.")
        except Exception as e:  # noqa: BLE001
            return erro(self.janela, f"Erro ao gerar o PDF:\n{e}")
        self.janela.statusBar().showMessage(f"PDF salvo em {caminho}", 8000)
        abrir_arquivo(caminho)

    def excluir(self, ordem_id):
        if not ordem_id:
            return erro(self.janela, "Selecione uma ordem de serviço.")
        o = self.db.obter_ordem(ordem_id)
        if confirmar(self.janela, f"Excluir definitivamente a OS Nº {o['numero']} de {o['cliente'].get('nome')}?\n"
                                  "Essa ação não pode ser desfeita."):
            self.db.excluir_ordem(ordem_id)
            self.janela.atualizar_tudo()


def tabela_ordens(tabela, ordens, mostrar_cliente=True):
    cab = ["Nº", "Abertura", "Cliente", "Veículo", "Status", "Total"]
    if not mostrar_cliente:
        cab.remove("Cliente")
    preparar_tabela(tabela, cab, estica=2 if mostrar_cliente else 2)
    tabela.setRowCount(len(ordens))
    for r, o in enumerate(ordens):
        vei = " ".join(x for x in [o.get("placa"), o.get("modelo")] if x)
        cols = [item(o["numero"], o["id"]), item(data_br(o["data_abertura"]))]
        if mostrar_cliente:
            cols.append(item(o["cliente_nome"]))
        cols += [item(vei), item(o["status"]), item(moeda(o["total_geral"]), alinhar_direita=True)]
        for c, it in enumerate(cols):
            tabela.setItem(r, c, it)


# =====================================================================  ABA ORDENS
class AbaOrdens(QtWidgets.QWidget):
    def __init__(self, janela):
        super().__init__()
        self.db, self.acoes = janela.db, janela.acoes

        self.busca = QtWidgets.QLineEdit()
        self.busca.setPlaceholderText("Buscar por nº, cliente, placa, modelo ou defeito…")
        self.busca.setClearButtonEnabled(True)
        self.status = QtWidgets.QComboBox()
        self.status.addItem("Todos os status", None)
        for s in STATUS_OS:
            self.status.addItem(s, s)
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

        self.tabela = QtWidgets.QTableWidget()
        self.lbl = QtWidgets.QLabel()

        bts = QtWidgets.QHBoxLayout()
        b_nova = QtWidgets.QPushButton("Nova OS")
        b_abrir = QtWidgets.QPushButton("Abrir / editar")
        b_pdf = QtWidgets.QPushButton("Gerar PDF")
        b_exc = QtWidgets.QPushButton("Excluir")
        for b in (b_nova, b_abrir, b_pdf, b_exc):
            bts.addWidget(b)
        bts.addStretch(1)
        bts.addWidget(self.lbl)

        lay = QtWidgets.QVBoxLayout(self)
        lay.addLayout(filtros)
        lay.addWidget(self.tabela)
        lay.addLayout(bts)

        self.busca.textChanged.connect(self.atualizar)
        self.status.currentIndexChanged.connect(self.atualizar)
        self.usar_periodo.toggled.connect(self._periodo)
        self.de.dateChanged.connect(self.atualizar)
        self.ate.dateChanged.connect(self.atualizar)
        self.tabela.doubleClicked.connect(lambda: self.acoes.editar(id_selecionado(self.tabela)))
        b_nova.clicked.connect(lambda: self.acoes.nova())
        b_abrir.clicked.connect(lambda: self.acoes.editar(id_selecionado(self.tabela)))
        b_pdf.clicked.connect(lambda: self.acoes.pdf(id_selecionado(self.tabela)))
        b_exc.clicked.connect(lambda: self.acoes.excluir(id_selecionado(self.tabela)))

    def _periodo(self, on):
        self.de.setEnabled(on)
        self.ate.setEnabled(on)
        self.atualizar()

    def atualizar(self):
        per = self.usar_periodo.isChecked()
        ordens = self.db.listar_ordens(self.busca.text(), self.status.currentData(),
                                       ler_data(self.de) if per else None, ler_data(self.ate) if per else None)
        tabela_ordens(self.tabela, ordens)
        total = sum(o["total_geral"] for o in ordens)
        self.lbl.setText(f"{len(ordens)} OS listadas · soma {moeda(total)}")


# =====================================================================  ABA CLIENTES E VEÍCULOS
class AbaClientes(QtWidgets.QWidget):
    def __init__(self, janela):
        super().__init__()
        self.db, self.acoes = janela.db, janela.acoes

        # clientes
        self.busca = QtWidgets.QLineEdit()
        self.busca.setPlaceholderText("Buscar cliente por nome, CPF/CNPJ, telefone ou placa…")
        self.busca.setClearButtonEnabled(True)
        self.t_cli = QtWidgets.QTableWidget()
        b_cn = QtWidgets.QPushButton("Novo cliente")
        b_ce = QtWidgets.QPushButton("Editar")
        b_cx = QtWidgets.QPushButton("Excluir")
        bc = QtWidgets.QHBoxLayout()
        for b in (b_cn, b_ce, b_cx):
            bc.addWidget(b)
        bc.addStretch(1)
        w_cli = QtWidgets.QGroupBox("Clientes")
        lc = QtWidgets.QVBoxLayout(w_cli)
        lc.addWidget(self.busca)
        lc.addWidget(self.t_cli)
        lc.addLayout(bc)

        # veículos
        self.t_vei = QtWidgets.QTableWidget()
        b_vn = QtWidgets.QPushButton("Novo veículo")
        b_ve = QtWidgets.QPushButton("Editar")
        b_vx = QtWidgets.QPushButton("Excluir")
        bv = QtWidgets.QHBoxLayout()
        for b in (b_vn, b_ve, b_vx):
            bv.addWidget(b)
        bv.addStretch(1)
        self.w_vei = QtWidgets.QGroupBox("Veículos do cliente")
        lv = QtWidgets.QVBoxLayout(self.w_vei)
        lv.addWidget(self.t_vei)
        lv.addLayout(bv)

        # histórico
        self.t_os = QtWidgets.QTableWidget()
        b_on = QtWidgets.QPushButton("Nova OS")
        b_oa = QtWidgets.QPushButton("Abrir OS")
        b_op = QtWidgets.QPushButton("PDF")
        b_todas = QtWidgets.QPushButton("Ver todas do cliente")
        b_todas.setToolTip("Limpa a seleção de veículo e mostra todas as OS do cliente")
        bo = QtWidgets.QHBoxLayout()
        for b in (b_on, b_oa, b_op, b_todas):
            bo.addWidget(b)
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
        b_cn.clicked.connect(self._novo_cliente)
        b_ce.clicked.connect(self._editar_cliente)
        b_cx.clicked.connect(self._excluir_cliente)
        b_vn.clicked.connect(self._novo_veiculo)
        b_ve.clicked.connect(self._editar_veiculo)
        b_vx.clicked.connect(self._excluir_veiculo)
        b_on.clicked.connect(lambda: self.acoes.nova(self._cid(), id_selecionado(self.t_vei)))
        b_oa.clicked.connect(lambda: self.acoes.editar(id_selecionado(self.t_os)))
        b_op.clicked.connect(lambda: self.acoes.pdf(id_selecionado(self.t_os)))
        b_todas.clicked.connect(self.t_vei.clearSelection)

    def _cid(self):
        return id_selecionado(self.t_cli)

    def atualizar(self, selecionar=None):
        selecionar = selecionar or self._cid()
        clientes = self.db.listar_clientes(self.busca.text())
        preparar_tabela(self.t_cli, ["Nome", "CPF/CNPJ", "Telefone/Celular", "Placas", "OS"])
        h = self.t_cli.horizontalHeader()
        h.setSectionResizeMode(0, QtWidgets.QHeaderView.Interactive)
        self.t_cli.setColumnWidth(0, 230)
        self.t_cli.blockSignals(True)
        self.t_cli.setRowCount(len(clientes))
        linha_sel = 0 if clientes else -1
        for r, c in enumerate(clientes):
            self.t_cli.setItem(r, 0, item(c["nome"], c["id"]))
            self.t_cli.setItem(r, 1, item(c["cpf_cnpj"]))
            self.t_cli.setItem(r, 2, item(" / ".join(x for x in [c["telefone"], c["celular"]] if x)))
            self.t_cli.setItem(r, 3, item(c["placas"]))
            self.t_cli.setItem(r, 4, item(c["qtd_ordens"], alinhar_direita=True))
            if c["id"] == selecionar:
                linha_sel = r
        self.t_cli.blockSignals(False)
        if linha_sel >= 0:
            self.t_cli.selectRow(linha_sel)
        self._cliente_sel()

    def _cliente_sel(self, selecionar_vei=None):
        cid = self._cid()
        c = self.db.obter_cliente(cid) if cid else None
        self.w_vei.setTitle(f"Veículos de {c['nome']}" if c else "Veículos do cliente")
        veic = self.db.listar_veiculos(cid) if cid else []
        preparar_tabela(self.t_vei, ["Placa", "Marca", "Modelo", "Ano", "Tipo", "OS"], estica=2)
        self.t_vei.blockSignals(True)
        self.t_vei.setRowCount(len(veic))
        for r, v in enumerate(veic):
            self.t_vei.setItem(r, 0, item(v["placa"], v["id"]))
            for col, k in enumerate(["marca", "modelo", "ano", "tipo"], start=1):
                self.t_vei.setItem(r, col, item(v[k]))
            self.t_vei.setItem(r, 5, item(v["qtd_ordens"], alinhar_direita=True))
            if v["id"] == selecionar_vei:
                self.t_vei.selectRow(r)
        self.t_vei.blockSignals(False)
        self._carregar_os()

    def _carregar_os(self):
        cid, vid = self._cid(), id_selecionado(self.t_vei)
        if vid:
            v = self.db.obter_veiculo(vid)
            self.w_os.setTitle(f"Histórico de OS do veículo {v.get('placa') or v.get('modelo')}")
        else:
            self.w_os.setTitle("Histórico de OS do cliente")
        ordens = self.db.listar_ordens(cliente_id=cid, veiculo_id=vid) if cid else []
        tabela_ordens(self.t_os, ordens, mostrar_cliente=False)

    def _novo_cliente(self):
        dlg = ClienteDialog(self.db, parent=self)
        if dlg.exec_():
            self.busca.clear()
            self.atualizar(dlg.cliente_id)

    def _editar_cliente(self):
        if not self._cid():
            return erro(self, "Selecione um cliente.")
        dlg = ClienteDialog(self.db, self._cid(), parent=self)
        if dlg.exec_():
            self.atualizar(dlg.cliente_id)

    def _excluir_cliente(self):
        cid = self._cid()
        if not cid:
            return erro(self, "Selecione um cliente.")
        c = self.db.obter_cliente(cid)
        if confirmar(self, f"Excluir o cliente {c['nome']} e seus veículos?"):
            try:
                self.db.excluir_cliente(cid)
            except ValueError as e:
                return erro(self, e)
            self.atualizar()

    def _novo_veiculo(self):
        if not self._cid():
            return erro(self, "Selecione o cliente dono do veículo.")
        dlg = VeiculoDialog(self.db, cliente_id=self._cid(), parent=self)
        if dlg.exec_():
            self.atualizar()
            self._cliente_sel(dlg.veiculo_id)

    def _editar_veiculo(self):
        vid = id_selecionado(self.t_vei)
        if not vid:
            return erro(self, "Selecione um veículo.")
        dlg = VeiculoDialog(self.db, vid, parent=self)
        if dlg.exec_():
            self.atualizar(self.db.obter_veiculo(vid)["cliente_id"])
            self._cliente_sel(vid)

    def _excluir_veiculo(self):
        vid = id_selecionado(self.t_vei)
        if not vid:
            return erro(self, "Selecione um veículo.")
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
        self.busca.setPlaceholderText("Buscar por descrição ou código…")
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
        self.tabela = QtWidgets.QTableWidget()
        b_n = QtWidgets.QPushButton("Novo item")
        b_e = QtWidgets.QPushButton("Editar")
        b_x = QtWidgets.QPushButton("Excluir")
        b = QtWidgets.QHBoxLayout()
        for x in (b_n, b_e, b_x):
            b.addWidget(x)
        b.addStretch(1)
        lay = QtWidgets.QVBoxLayout(self)
        lay.addLayout(f)
        lay.addWidget(self.tabela)
        lay.addLayout(b)

        self.busca.textChanged.connect(self.atualizar)
        self.tipo.currentIndexChanged.connect(self.atualizar)
        self.inativos.toggled.connect(self.atualizar)
        self.tabela.doubleClicked.connect(self._editar)
        b_n.clicked.connect(self._novo)
        b_e.clicked.connect(self._editar)
        b_x.clicked.connect(self._excluir)

    def atualizar(self):
        itens = self.db.listar_itens(self.tipo.currentData(), self.busca.text(),
                                     somente_ativos=not self.inativos.isChecked())
        preparar_tabela(self.tabela, ["Tipo", "Código", "Descrição", "Un.", "Preço", "Ativo"], estica=2)
        self.tabela.setRowCount(len(itens))
        for r, i in enumerate(itens):
            self.tabela.setItem(r, 0, item(TIPOS_ITEM[i["tipo"]], i["id"]))
            self.tabela.setItem(r, 1, item(i["codigo"]))
            self.tabela.setItem(r, 2, item(i["descricao"]))
            self.tabela.setItem(r, 3, item(i["unidade"]))
            self.tabela.setItem(r, 4, item(moeda(i["preco"]), alinhar_direita=True))
            self.tabela.setItem(r, 5, item("Sim" if i["ativo"] else "Não"))

    def _novo(self):
        if ItemCatalogoDialog(self.db, tipo=self.tipo.currentData() or "servico", parent=self).exec_():
            self.atualizar()

    def _editar(self):
        iid = id_selecionado(self.tabela)
        if not iid:
            return erro(self, "Selecione um item.")
        if ItemCatalogoDialog(self.db, iid, parent=self).exec_():
            self.atualizar()

    def _excluir(self):
        iid = id_selecionado(self.tabela)
        if not iid:
            return erro(self, "Selecione um item.")
        i = self.db.obter_item(iid)
        if confirmar(self, f"Excluir \"{i['descricao']}\" do catálogo?\n"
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
        b_salvar = QtWidgets.QPushButton("Salvar configurações")
        box = QtWidgets.QGroupBox("Dados que aparecem no PDF")
        lb = QtWidgets.QVBoxLayout(box)
        lb.addLayout(f)
        lb.addWidget(b_salvar, 0, QtCore.Qt.AlignRight)

        self.lbl_db = QtWidgets.QLabel()
        self.lbl_db.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        b_backup = QtWidgets.QPushButton("Fazer cópia de segurança…")
        b_abrir_pasta = QtWidgets.QPushButton("Abrir pasta dos PDFs")
        bk = QtWidgets.QGroupBox("Banco de dados e backup")
        lk = QtWidgets.QVBoxLayout(bk)
        lk.addWidget(self.lbl_db)
        lk.addWidget(QtWidgets.QLabel("Recomendado: faça uma cópia de segurança regularmente em um pendrive ou "
                                      "HD externo."))
        hb = QtWidgets.QHBoxLayout()
        hb.addWidget(b_backup)
        hb.addWidget(b_abrir_pasta)
        hb.addStretch(1)
        lk.addLayout(hb)

        lay = QtWidgets.QVBoxLayout(self)
        lay.addWidget(box)
        lay.addWidget(bk)
        lay.addStretch(1)

        b_pasta.clicked.connect(self._escolher_pasta)
        b_salvar.clicked.connect(self._salvar)
        b_backup.clicked.connect(self._backup)
        b_abrir_pasta.clicked.connect(self._abrir_pasta)

    def atualizar(self):
        cfg = self.db.get_config()
        for k, w in self.campos.items():
            w.setText(cfg.get(k, ""))
        self.rodape.setPlainText(cfg.get("pdf_texto_rodape", ""))
        self.pasta.setText(cfg.get("pdf_pasta", ""))
        r = self.db.resumo()
        self.lbl_db.setText(f"Arquivo do banco: {self.db.caminho}\n"
                            f"{r['clientes']} clientes · {r['veiculos']} veículos · {r['ordens']} OS "
                            f"({r['abertas']} em aberto)")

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
        self.acoes = AcoesOS(self)
        self.setWindowTitle(f"OsMaker {__version__} — Ordens de Serviço")
        self.resize(1200, 760)

        self.abas = QtWidgets.QTabWidget()
        self.aba_os = AbaOrdens(self)
        self.aba_cli = AbaClientes(self)
        self.aba_cat = AbaCatalogo(self)
        self.aba_cfg = AbaConfig(self)
        self.abas.addTab(self.aba_os, "Ordens de serviço")
        self.abas.addTab(self.aba_cli, "Clientes e veículos")
        self.abas.addTab(self.aba_cat, "Produtos e serviços")
        self.abas.addTab(self.aba_cfg, "Configurações")
        self.setCentralWidget(self.abas)
        self.atualizar_tudo()

        if self.db.get_config().get("oficina_nome") in ("", "Minha Oficina"):
            self.statusBar().showMessage("Dica: preencha os dados da oficina na aba Configurações "
                                         "para aparecerem no PDF.")

    def atualizar_tudo(self):
        self.aba_os.atualizar()
        self.aba_cli.atualizar()
        self.aba_cat.atualizar()
        self.aba_cfg.atualizar()
