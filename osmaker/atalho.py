"""
Atalhos do Windows (área de trabalho e Menu Iniciar) com a logo do OsMaker.

Sem bibliotecas extras: as pastas vêm da API do Windows (ctypes) e o .lnk é criado pelo
PowerShell (objeto WScript.Shell, presente em todo Windows).
"""

import ctypes
import shutil
import subprocess
import sys
from pathlib import Path

from .util import pasta_app, recurso

NOME = "OsMaker"
CSIDL_DESKTOP = 0x10   # Área de trabalho do usuário
CSIDL_PROGRAMS = 0x02  # Menu Iniciar > Programas do usuário


def disponivel():
    """Só faz sentido no Windows e rodando como OsMaker.exe."""
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


def _pasta_windows(csidl):
    buf = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf) != 0:
        return None
    return Path(buf.value)


def caminhos():
    """Caminhos dos dois atalhos (.lnk)."""
    res = []
    for csidl in (CSIDL_DESKTOP, CSIDL_PROGRAMS):
        p = _pasta_windows(csidl)
        if p:
            res.append(p / f"{NOME}.lnk")
    return res


def existem():
    return all(p.exists() for p in caminhos())


def _icone_fixo():
    """Copia a logo para dados/OsMaker.ico. O atalho usa esse arquivo, que não muda nas atualizações
    e não depende do cache de ícones do Windows para o .exe."""
    destino = pasta_app() / "dados" / "OsMaker.ico"
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copyfile(recurso("icone.ico"), destino)
    except OSError:
        pass
    return destino


def _ps(texto):
    return "'" + str(texto).replace("'", "''") + "'"


def criar():
    """Cria (ou recria) os atalhos. Retorna a lista de atalhos criados."""
    exe = Path(sys.executable).resolve()
    icone = _icone_fixo()
    alvos = caminhos()
    comandos = ["$s = New-Object -ComObject WScript.Shell"]
    for lnk in alvos:
        lnk.parent.mkdir(parents=True, exist_ok=True)
        comandos += [
            f"$l = $s.CreateShortcut({_ps(lnk)})",
            f"$l.TargetPath = {_ps(exe)}",
            f"$l.WorkingDirectory = {_ps(exe.parent)}",
            f"$l.IconLocation = {_ps(str(icone) + ',0')}",
            "$l.Description = 'OsMaker - Ordens de Serviço'",
            "$l.Save()",
        ]
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                    "-Command", "; ".join(comandos)],
                   check=True, timeout=30, capture_output=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    atualizar_icones(exe)
    return [p for p in alvos if p.exists()]


def atualizar_icones(exe=None):
    """Pede ao Windows Explorer para redesenhar o ícone (útil depois de trocar o .exe)."""
    if sys.platform != "win32":
        return
    try:
        sh = ctypes.windll.shell32
        SHCNE_UPDATEITEM, SHCNE_ASSOCCHANGED = 0x00002000, 0x08000000
        SHCNF_PATHW, SHCNF_IDLIST, SHCNF_FLUSH = 0x0005, 0x0000, 0x1000
        if exe:
            sh.SHChangeNotify(SHCNE_UPDATEITEM, SHCNF_PATHW | SHCNF_FLUSH, ctypes.c_wchar_p(str(exe)), None)
        sh.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST | SHCNF_FLUSH, None, None)
    except Exception:  # noqa: BLE001
        pass


def renovar_icone_do_exe():
    """Depois de uma atualização: copia a logo nova e avisa o Explorer."""
    if disponivel():
        _icone_fixo()
        atualizar_icones(Path(sys.executable).resolve())

