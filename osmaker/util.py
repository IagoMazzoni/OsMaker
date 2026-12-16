"""Funções auxiliares de interface e caminhos."""

import sys
from pathlib import Path

from PyQt5 import QtCore, QtGui, QtWidgets

from .pdf_generator import moeda  # noqa: F401  (reexportado)


def pasta_app():
    """Pasta do programa (ao lado do .exe quando empacotado, ou do main.py)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def recurso(nome):
    """Arquivo da pasta osmaker/recursos (funciona também dentro do .exe)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "osmaker" / "recursos" / nome


def pasta_pdf_padrao():
    docs = Path.home() / "Documents"
    if not docs.exists():
        docs = Path.home()
    return docs / "OsMaker" / "PDFs"


def parse_num(texto, padrao=0.0):
    """Aceita '1.234,56', '1234,56', '1234.56', 'R$ 10'."""
    s = str(texto or "").replace("R$", "").strip().replace(" ", "")
    if not s:
        return padrao
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return padrao


def fmt_num(v):
    v = float(v or 0)
    if v == int(v):
        return str(int(v))
    return f"{v:.3f}".rstrip("0").replace(".", ",")


def fmt_valor(v):
    return f"{float(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def campo_dinheiro(valor=0.0):
    w = QtWidgets.QDoubleSpinBox()
    w.setLocale(QtCore.QLocale(QtCore.QLocale.Portuguese, QtCore.QLocale.Brazil))
    w.setPrefix("R$ ")
    w.setDecimals(2)
    w.setMaximum(99_999_999)
    w.setGroupSeparatorShown(True)
    w.setValue(float(valor or 0))
    return w


def campo_data(iso=None, permite_vazio=False):
    w = QtWidgets.QDateEdit()
    w.setCalendarPopup(True)
    w.setDisplayFormat("dd/MM/yyyy")
    if permite_vazio:
        w.setMinimumDate(QtCore.QDate(1900, 1, 1))
        w.setSpecialValueText(" ")
    d = QtCore.QDate.fromString(iso[:10], "yyyy-MM-dd") if iso else QtCore.QDate()
    if d.isValid():
        w.setDate(d)
    elif permite_vazio:
        w.setDate(w.minimumDate())
    else:
        w.setDate(QtCore.QDate.currentDate())
    return w


def ler_data(w, permite_vazio=False):
    if permite_vazio and w.date() == w.minimumDate():
        return ""
    return w.date().toString("yyyy-MM-dd")


def data_br(iso):
    d = QtCore.QDate.fromString((iso or "")[:10], "yyyy-MM-dd")
    return d.toString("dd/MM/yyyy") if d.isValid() else (iso or "")


def erro(parent, msg):
    QtWidgets.QMessageBox.warning(parent, "Atenção", str(msg))


def confirmar(parent, msg):
    r = QtWidgets.QMessageBox.question(parent, "Confirmar", msg,
                                       QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                                       QtWidgets.QMessageBox.No)
    return r == QtWidgets.QMessageBox.Yes


def abrir_arquivo(caminho):
    QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(caminho)))


def item(texto, dado=None, alinhar_direita=False, ordenar=None):
    it = ItemOrdenavel("" if texto is None else str(texto))
    if ordenar is not None:
        it.setData(QtCore.Qt.UserRole + 1, ordenar)
    it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)
    if dado is not None:
        it.setData(QtCore.Qt.UserRole, dado)
    if alinhar_direita:
        it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
    return it


def preparar_tabela(tabela, cabecalhos, estica=None):
    tabela.setColumnCount(len(cabecalhos))
    tabela.setHorizontalHeaderLabels(cabecalhos)
    tabela.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
    tabela.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
    tabela.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
    tabela.setAlternatingRowColors(True)
    tabela.verticalHeader().setVisible(False)
    h = tabela.horizontalHeader()
    h.setSortIndicatorShown(True)
    h.setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
    if estica is not None:
        h.setSectionResizeMode(estica, QtWidgets.QHeaderView.Stretch)


def id_selecionado(tabela):
    linhas = tabela.selectionModel().selectedRows() if tabela.selectionModel() else []
    if not linhas:
        return None
    it = tabela.item(linhas[0].row(), 0)
    return it.data(QtCore.Qt.UserRole) if it else None


# ---------------------------------------------------------------- IHC: tabela, cores, ações

CORES_STATUS = {
    # status: (fundo, texto)
    "Orçamento": ("#eceff3", "#44505c"),
    "Aberta": ("#dbe9ff", "#0b4a9e"),
    "Em andamento": ("#fff1c9", "#7a5300"),
    "Aguardando peças": ("#ffe0c7", "#8a3c00"),
    "Concluída": ("#d8f3dc", "#1b6630"),
    "Entregue": ("#e3e3e3", "#3a3a3a"),
    "Cancelada": ("#fbdada", "#9b1c1c"),
}
STATUS_PENDENTES = ("Orçamento", "Aberta", "Em andamento", "Aguardando peças")

ESTILO = """
QPushButton { padding: 5px 12px; }
QPushButton[primario="true"] { background: #1f5fae; color: white; border: 1px solid #174a87;
                               border-radius: 3px; font-weight: bold; }
QPushButton[primario="true"]:hover { background: #2a70c6; }
QPushButton[primario="true"]:disabled { background: #9db5d3; }
QPushButton[perigo="true"] { color: #9b1c1c; }
QPushButton:disabled { color: #9a9a9a; }
QLineEdit[invalido="true"], QComboBox[invalido="true"] { border: 2px solid #d93025; }
QGroupBox { font-weight: bold; }
QTableView { selection-background-color: #2f6fbd; }
"""


def marcar(widget, **props):
    """Define propriedades usadas no estilo (primario, perigo, invalido) e reaplica o estilo."""
    for k, v in props.items():
        widget.setProperty(k, v)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class ItemOrdenavel(QtWidgets.QTableWidgetItem):
    """Item que ordena pelo valor real (número/data) e não pelo texto exibido."""

    def __lt__(self, outro):
        a = self.data(QtCore.Qt.UserRole + 1)
        b = outro.data(QtCore.Qt.UserRole + 1)
        if a is not None and b is not None:
            try:
                return a < b
            except TypeError:
                pass
        return self.text().lower() < outro.text().lower()


class Tabela(QtWidgets.QTableWidget):
    """Tabela somente leitura com: mensagem quando vazia, ordenação por coluna, menu de contexto."""

    def __init__(self, texto_vazio="Nada para mostrar.", parent=None):
        super().__init__(parent)
        self.texto_vazio = texto_vazio
        self.setContextMenuPolicy(QtCore.Qt.ActionsContextMenu)
        self.setWordWrap(False)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.rowCount() == 0 and self.texto_vazio:
            p = QtGui.QPainter(self.viewport())
            p.setPen(QtGui.QColor("#888888"))
            r = self.viewport().rect().adjusted(20, 20, -20, -20)
            p.drawText(r, QtCore.Qt.AlignHCenter | QtCore.Qt.AlignTop | QtCore.Qt.TextWordWrap, self.texto_vazio)

    def preencher(self, linhas, id_manter=None):
        """linhas: lista de listas de QTableWidgetItem (o 1º item de cada linha guarda o id)."""
        ordem = self.horizontalHeader().sortIndicatorSection(), self.horizontalHeader().sortIndicatorOrder()
        self.setSortingEnabled(False)
        self.blockSignals(True)
        self.clearContents()
        self.setRowCount(len(linhas))
        for r, cols in enumerate(linhas):
            for c, it in enumerate(cols):
                self.setItem(r, c, it)
        self.setSortingEnabled(True)
        if ordem[0] >= 0 and ordem[0] < self.columnCount():
            self.sortItems(*ordem)
        self.blockSignals(False)
        if id_manter is not None:
            self.selecionar_id(id_manter)
        self.itemSelectionChanged.emit()
        self.viewport().update()

    def selecionar_id(self, id_):
        for r in range(self.rowCount()):
            it = self.item(r, 0)
            if it and it.data(QtCore.Qt.UserRole) == id_:
                self.selectRow(r)
                self.scrollToItem(it)
                return True
        return False


def acao(parent, texto, slot, atalho=None, alvo=None, precisa_selecao=False):
    """Cria uma QAction. Se 'alvo' for uma tabela, o atalho só vale com ela em foco e a ação
    aparece no menu do botão direito dela."""
    a = QtWidgets.QAction(texto, parent)
    if atalho:
        a.setShortcut(QtGui.QKeySequence(atalho))
    a.triggered.connect(lambda _=False: slot())
    if alvo is not None:
        a.setShortcutContext(QtCore.Qt.WidgetWithChildrenShortcut)
        alvo.addAction(a)
    a.precisa_selecao = precisa_selecao
    return a


def botao(a: QtWidgets.QAction, primario=False, perigo=False):
    """Botão ligado a uma ação: mesmo texto, mesmo habilitado/desabilitado, dica com o atalho."""
    b = QtWidgets.QPushButton(a.text())
    b.clicked.connect(a.trigger)

    def sincronizar():
        b.setEnabled(a.isEnabled())
        atalho = a.shortcut().toString(QtGui.QKeySequence.NativeText)
        b.setToolTip(f"{a.text()}  ({atalho})" if atalho else a.text())
    a.changed.connect(sincronizar)
    sincronizar()
    if primario or perigo:
        marcar(b, primario=primario, perigo=perigo)
    return b


def ligar_selecao(tabela, acoes):
    """Habilita as ações que precisam de uma linha selecionada somente quando há seleção."""
    def atualizar():
        tem = bool(tabela.selectionModel() and tabela.selectionModel().selectedRows())
        for a in acoes:
            if getattr(a, "precisa_selecao", False):
                a.setEnabled(tem)
    tabela.itemSelectionChanged.connect(atualizar)
    atualizar()


def formatar_documento(texto):
    """Formata CPF (11 dígitos) ou CNPJ (14 dígitos); outros textos ficam como estão."""
    d = "".join(c for c in texto or "" if c.isdigit())
    if len(d) == 11:
        return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
    if len(d) == 14:
        return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"
    return (texto or "").strip()


def formatar_telefone(texto):
    d = "".join(c for c in texto or "" if c.isdigit())
    if len(d) == 11:
        return f"({d[:2]}) {d[2:7]}-{d[7:]}"
    if len(d) == 10:
        return f"({d[:2]}) {d[2:6]}-{d[6:]}"
    return (texto or "").strip()
