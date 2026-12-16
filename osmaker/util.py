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


def item(texto, dado=None, alinhar_direita=False):
    it = QtWidgets.QTableWidgetItem("" if texto is None else str(texto))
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
    tabela.setSortingEnabled(False)
    h = tabela.horizontalHeader()
    h.setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
    if estica is not None:
        h.setSectionResizeMode(estica, QtWidgets.QHeaderView.Stretch)


def id_selecionado(tabela):
    linhas = tabela.selectionModel().selectedRows() if tabela.selectionModel() else []
    if not linhas:
        return None
    it = tabela.item(linhas[0].row(), 0)
    return it.data(QtCore.Qt.UserRole) if it else None
