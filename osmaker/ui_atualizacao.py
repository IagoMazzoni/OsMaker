"""Telas e fluxo da atualização do programa."""

from datetime import datetime
from pathlib import Path

from PyQt5 import QtCore, QtGui, QtWidgets

from . import __version__
from . import atualizacao as atu
from .util import confirmar, erro, marcar, pasta_app


class VerificadorThread(QtCore.QThread):
    """Consulta a última versão sem travar a tela."""
    resultado = QtCore.pyqtSignal(object)

    def run(self):
        self.resultado.emit(atu.buscar_ultima_versao(timeout=3))


class DownloadThread(QtCore.QThread):
    progresso = QtCore.pyqtSignal(int, int)
    concluido = QtCore.pyqtSignal(str)
    falhou = QtCore.pyqtSignal(str)

    def __init__(self, url, destino, sha):
        super().__init__()
        self.url, self.destino, self.sha = url, destino, sha
        self.cancelar = False

    def run(self):
        try:
            atu.baixar(self.url, self.destino, lambda b, t: self.progresso.emit(b, t), lambda: self.cancelar)
            atu.conferir_exe(self.destino, self.sha)
        except atu.ErroAtualizacao as e:
            Path(self.destino).unlink(missing_ok=True)
            return self.falhou.emit(str(e))
        self.concluido.emit(str(self.destino))


class NovidadesDialog(QtWidgets.QDialog):
    def __init__(self, info, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Nova versão disponível")
        self.resize(560, 420)
        titulo = QtWidgets.QLabel(f"<h3>OsMaker {info['versao']} está disponível</h3>"
                                  f"Você está usando a versão {__version__}.")
        notas = QtWidgets.QTextBrowser()
        notas.setOpenExternalLinks(False)
        notas.setMarkdown(info.get("notas") or "_Sem descrição das novidades._")
        aviso = QtWidgets.QLabel("Antes de atualizar é feita uma cópia de segurança do banco de dados. "
                                 "O sistema fecha e reabre sozinho em alguns segundos.")
        aviso.setWordWrap(True)
        aviso.setStyleSheet("color:#555")

        bb = QtWidgets.QDialogButtonBox()
        if atu.empacotado():
            b_ok = bb.addButton("Atualizar agora", QtWidgets.QDialogButtonBox.AcceptRole)
            marcar(b_ok, primario=True)
        else:
            aviso.setText("Você está rodando pelo código-fonte (python main.py). A troca automática só funciona "
                          "no OsMaker.exe; aqui, atualize os arquivos pelo GitHub.")
            b_pag = bb.addButton("Abrir página da versão", QtWidgets.QDialogButtonBox.ActionRole)
            b_pag.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(info["pagina"])))
        bb.addButton("Depois", QtWidgets.QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)

        lay = QtWidgets.QVBoxLayout(self)
        lay.addWidget(titulo)
        lay.addWidget(QtWidgets.QLabel("Novidades:"))
        lay.addWidget(notas, 1)
        lay.addWidget(aviso)
        lay.addWidget(bb)


class GerenciadorAtualizacao(QtCore.QObject):
    """Liga a verificação/instalação à janela principal."""

    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self.db = janela.db
        self._threads = []

    # ------------------------------------------------------------ verificação
    def verificar(self, manual=False):
        t = VerificadorThread(self)
        t.resultado.connect(lambda info: self._resultado(info, manual))
        t.finished.connect(lambda: self._threads.remove(t) if t in self._threads else None)
        self._threads.append(t)
        if manual:
            self.janela.statusBar().showMessage("Verificando atualizações…")
        t.start()

    def _resultado(self, info, manual):
        if manual:
            self.janela.statusBar().clearMessage()
        if info is None:
            if manual:
                erro(self.janela, "Não foi possível consultar atualizações agora (sem internet ou nenhuma "
                                  "versão publicada). O sistema continua funcionando normalmente.")
            return
        if not atu.eh_mais_nova(info["versao"]):
            if manual:
                QtWidgets.QMessageBox.information(self.janela, "Atualizações",
                                                  f"Você já está na versão mais recente ({__version__}).")
            return
        if NovidadesDialog(info, self.janela).exec_() and atu.empacotado():
            self._baixar_e_instalar(info)

    # ------------------------------------------------------------ download pela internet
    def _baixar_e_instalar(self, info):
        if not info.get("sha256"):
            if not confirmar(self.janela, "Esta versão foi publicada sem o código de conferência (SHA-256), "
                                          "então não dá para garantir que o download chegou íntegro.\n\n"
                                          "Continuar mesmo assim?"):
                return
        destino = atu.exe_atual().with_name("OsMaker_novo.exe")
        prog = QtWidgets.QProgressDialog("Baixando a nova versão…", "Cancelar", 0, 100, self.janela)
        prog.setWindowTitle("Atualizando")
        prog.setWindowModality(QtCore.Qt.WindowModal)
        prog.setMinimumDuration(0)
        prog.setValue(0)

        t = DownloadThread(info["url_exe"], destino, info.get("sha256"))
        self._threads.append(t)

        def progresso(b, total):
            total = total or info.get("tamanho") or 0
            if total:
                prog.setValue(int(b * 100 / total))
                prog.setLabelText(f"Baixando a nova versão… {b / 1e6:.1f} de {total / 1e6:.1f} MB")

        def falhou(msg):
            prog.close()
            erro(self.janela, f"{msg}\n\nNada foi alterado; você continua na versão {__version__}.")

        def concluido(caminho):
            prog.setLabelText("Instalando…")
            prog.setCancelButton(None)
            self._instalar(caminho, info["versao"])
            prog.close()

        t.progresso.connect(progresso)
        t.falhou.connect(falhou)
        t.concluido.connect(concluido)
        prog.canceled.connect(lambda: setattr(t, "cancelar", True))
        t.start()

    # ------------------------------------------------------------ pendrive / pasta
    def atualizar_de_arquivo(self):
        if not atu.empacotado():
            return erro(self.janela, "A atualização por arquivo só funciona no OsMaker.exe "
                                     "(você está rodando pelo código-fonte).")
        arq, _ = QtWidgets.QFileDialog.getOpenFileName(
            self.janela, "Escolha o novo OsMaker.exe (pendrive ou pasta)", str(Path.home()),
            "Programa (*.exe)")
        if not arq:
            return
        if Path(arq).resolve() == atu.exe_atual():
            return erro(self.janela, "Esse é o próprio programa em uso. Escolha o arquivo novo.")
        sha = atu.sha_ao_lado(arq)
        if not sha and not confirmar(self.janela, "Não encontrei o arquivo de conferência "
                                                  f"\"{Path(arq).name}.sha256\" ao lado do .exe, então não dá para "
                                                  "garantir que ele está íntegro.\n\nInstalar mesmo assim?"):
            return
        try:
            atu.conferir_exe(arq, sha)
        except atu.ErroAtualizacao as e:
            return erro(self.janela, f"{e}\n\nNada foi alterado.")
        if confirmar(self.janela, "O sistema vai fazer uma cópia de segurança do banco, trocar o programa "
                                  "e reabrir. Continuar?"):
            self._instalar(arq, "arquivo")

    # ------------------------------------------------------------ troca do .exe
    def _instalar(self, novo_exe, versao):
        try:
            backup = self._backup_banco(versao)
        except Exception as e:  # noqa: BLE001
            return erro(self.janela, f"Não foi possível fazer a cópia de segurança do banco, então a "
                                     f"atualização foi interrompida.\n\n{e}")
        try:
            exe = atu.instalar(novo_exe)
        except (atu.ErroAtualizacao, OSError) as e:
            msg = str(e)
            if isinstance(e, PermissionError):
                msg = ("O Windows não permitiu trocar o programa nesta pasta. Mova a pasta do OsMaker para "
                       "um local do seu usuário (ex.: C:\\OsMaker) ou abra-o como administrador.")
            return erro(self.janela, f"{msg}\n\nVocê continua na versão {__version__}.")
        QtWidgets.QMessageBox.information(
            self.janela, "Atualização concluída",
            f"Programa atualizado. Cópia do banco salva em:\n{backup}\n\nO OsMaker será reaberto agora.")
        atu.reabrir(exe)
        self.janela.close()
        QtWidgets.QApplication.quit()

    def _backup_banco(self, versao):
        pasta = pasta_app() / "dados" / "backups"
        pasta.mkdir(parents=True, exist_ok=True)
        destino = pasta / f"antes_atualizacao_{versao}_{datetime.now():%Y-%m-%d_%H%M%S}.db"
        self.db.backup(destino)
        return destino
