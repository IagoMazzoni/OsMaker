#!/usr/bin/env python3
"""
OsMaker - Ordens de Serviço para oficina mecânica (funciona 100% offline).

Execute:  python main.py
"""

import shutil
import sys
import traceback

from PyQt5 import QtCore, QtWidgets

from osmaker.database import Database
from osmaker.main_window import MainWindow
from osmaker.util import ESTILO, pasta_app, recurso
from PyQt5 import QtGui


def caminho_banco():
    pasta = pasta_app() / "dados"
    pasta.mkdir(parents=True, exist_ok=True)
    banco = pasta / "osmaker.db"
    antigo = pasta_app() / "os_sqlite.db"  # banco da versão 1
    if not banco.exists() and antigo.exists():
        shutil.copy2(antigo, banco)  # o original fica intacto; a migração roda na cópia
    return banco


def main():
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName("OsMaker")
    app.setStyle("Fusion")
    app.setStyleSheet(ESTILO)
    app.setWindowIcon(QtGui.QIcon(str(recurso("icone.png"))))
    if sys.platform == "win32":
        # faz a barra de tarefas do Windows mostrar o ícone do OsMaker, e não o do Python
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("OsMaker.OrdensDeServico")
        except Exception:  # noqa: BLE001
            pass
    fonte = app.font()
    fonte.setPointSize(int(QtCore.QSettings("OsMaker", "OsMaker").value("fonte", 10)))
    app.setFont(fonte)
    QtCore.QLocale.setDefault(QtCore.QLocale(QtCore.QLocale.Portuguese, QtCore.QLocale.Brazil))

    def excecao(tipo, valor, tb):
        texto = "".join(traceback.format_exception(tipo, valor, tb))
        QtWidgets.QMessageBox.critical(None, "Erro inesperado", texto[-2000:])
    sys.excepthook = excecao

    db = Database(caminho_banco())
    janela = MainWindow(db)
    janela.show()
    codigo = app.exec_()
    db.fechar()
    sys.exit(codigo)


if __name__ == "__main__":
    main()
