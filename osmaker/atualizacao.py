"""
Atualização do programa (.exe) a partir das Releases do GitHub ou de um arquivo (pendrive/pasta).

Só usa a biblioteca padrão do Python. Sem internet, tudo falha em silêncio e o sistema segue normal.

Como funciona a troca do .exe no Windows: um .exe em uso não pode ser apagado nem sobrescrito, mas
pode ser RENOMEADO. Então o atual vira "OsMaker_antigo.exe", o novo assume o nome "OsMaker.exe",
o novo é aberto e o antigo é apagado na próxima abertura.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from . import __version__

REPOSITORIO = "IagoMazzoni/OsMaker"
URL_ULTIMA = f"https://api.github.com/repos/{REPOSITORIO}/releases/latest"
NOME_EXE = "OsMaker.exe"
SUFIXO_ANTIGO = "_antigo"
USER_AGENT = f"OsMaker-atualizador/{__version__}"


class ErroAtualizacao(Exception):
    pass


def versao_tupla(v):
    """'v2.10.1' -> (2, 10, 1). Partes não numéricas são ignoradas."""
    return tuple(int(n) for n in re.findall(r"\d+", str(v or ""))) or (0,)


def eh_mais_nova(remota, local=__version__):
    return versao_tupla(remota) > versao_tupla(local)


def empacotado():
    """True quando roda como .exe gerado pelo PyInstaller (só nesse caso dá para se auto-atualizar)."""
    return bool(getattr(sys, "frozen", False))


def exe_atual():
    return Path(sys.executable).resolve()


def _get(url, timeout, aceitar="application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": aceitar})
    return urllib.request.urlopen(req, timeout=timeout)


def _sha_de_texto(texto):
    m = re.search(r"\b([0-9a-fA-F]{64})\b", texto or "")
    return m.group(1).lower() if m else None


def buscar_ultima_versao(timeout=3):
    """
    Consulta a última Release publicada. Retorna dict ou None (sem internet, sem release, erro qualquer).
    {versao, notas, pagina, url_exe, tamanho, sha256}
    """
    try:
        with _get(URL_ULTIMA, timeout) as r:
            rel = json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001  - sem rede, repositório privado, limite da API...
        return None
    assets = {a.get("name"): a for a in rel.get("assets") or []}
    exe = assets.get(NOME_EXE)
    if not exe:
        return None
    sha = None
    digest = exe.get("digest") or ""  # o GitHub já informa "sha256:..." nos arquivos novos
    if digest.startswith("sha256:"):
        sha = digest.split(":", 1)[1].lower()
    if not sha and assets.get(NOME_EXE + ".sha256"):
        try:
            with _get(assets[NOME_EXE + ".sha256"]["browser_download_url"], timeout, "*/*") as r:
                sha = _sha_de_texto(r.read(4096).decode("utf-8", "ignore"))
        except Exception:  # noqa: BLE001
            sha = None
    return {
        "versao": (rel.get("tag_name") or "").lstrip("vV"),
        "notas": rel.get("body") or "",
        "pagina": rel.get("html_url") or f"https://github.com/{REPOSITORIO}/releases",
        "url_exe": exe.get("browser_download_url"),
        "tamanho": exe.get("size") or 0,
        "sha256": sha,
    }


def sha256_arquivo(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def baixar(url, destino, progresso=None, cancelado=lambda: False, timeout=20):
    """Baixa para 'destino' (passando por um .part). progresso(baixado, total)."""
    destino = Path(destino)
    parcial = destino.with_name(destino.name + ".part")
    try:
        with _get(url, timeout, "application/octet-stream") as r, open(parcial, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            baixado = 0
            while True:
                if cancelado():
                    raise ErroAtualizacao("Download cancelado.")
                bloco = r.read(256 * 1024)
                if not bloco:
                    break
                f.write(bloco)
                baixado += len(bloco)
                if progresso:
                    progresso(baixado, total)
        if total and baixado != total:
            raise ErroAtualizacao("O download veio incompleto. Tente de novo.")
        os.replace(parcial, destino)
    except ErroAtualizacao:
        parcial.unlink(missing_ok=True)
        raise
    except Exception as e:  # noqa: BLE001
        parcial.unlink(missing_ok=True)
        raise ErroAtualizacao(f"Falha no download: {e}") from e
    return destino


def conferir_exe(caminho, sha_esperado=None):
    """Garante que o arquivo é um executável do Windows e, se houver hash, que é idêntico ao publicado."""
    caminho = Path(caminho)
    if not caminho.is_file() or caminho.stat().st_size < 100_000:
        raise ErroAtualizacao("O arquivo baixado está vazio ou incompleto.")
    with open(caminho, "rb") as f:
        if f.read(2) != b"MZ":
            raise ErroAtualizacao("O arquivo não é um programa do Windows (.exe) válido.")
    if sha_esperado:
        obtido = sha256_arquivo(caminho)
        if obtido != sha_esperado.lower():
            raise ErroAtualizacao("O arquivo está corrompido (a conferência SHA-256 não bateu). "
                                  "Tente de novo mais tarde.")
    return True


def sha_ao_lado(caminho_exe):
    """Para atualização por pendrive: lê 'OsMaker.exe.sha256' ao lado do .exe, se existir."""
    p = Path(str(caminho_exe) + ".sha256")
    if p.is_file():
        return _sha_de_texto(p.read_text(encoding="utf-8", errors="ignore"))
    return None


def instalar(novo_exe, alvo=None):
    """Troca o .exe em uso pelo novo. Em caso de falha, desfaz e mantém o atual."""
    alvo = Path(alvo or exe_atual())
    antigo = alvo.with_name(alvo.stem + SUFIXO_ANTIGO + alvo.suffix)
    novo_exe = Path(novo_exe)
    try:
        antigo.unlink(missing_ok=True)
    except OSError:
        pass
    os.replace(alvo, antigo)  # permitido no Windows mesmo com o programa aberto
    try:
        if novo_exe.parent == alvo.parent:
            os.replace(novo_exe, alvo)
        else:
            shutil.copy2(novo_exe, alvo)
    except Exception as e:  # noqa: BLE001
        os.replace(antigo, alvo)  # desfaz
        raise ErroAtualizacao(f"Não foi possível instalar a nova versão: {e}") from e
    return alvo


def limpar_versao_antiga():
    """Apaga o 'OsMaker_antigo.exe' deixado pela última atualização (chamado ao abrir).
    Retorna True se havia um, ou seja, se o programa acabou de ser atualizado."""
    if not empacotado():
        return False
    alvo = exe_atual()
    antigo = alvo.with_name(alvo.stem + SUFIXO_ANTIGO + alvo.suffix)
    acabou_de_atualizar = antigo.exists()
    try:
        antigo.unlink(missing_ok=True)
    except OSError:
        pass
    for resto in alvo.parent.glob("*.part"):
        try:
            resto.unlink()
        except OSError:
            pass
    return acabou_de_atualizar


def reabrir(exe):
    flags = 0
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    env = os.environ.copy()
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"  # o novo .exe não deve herdar a pasta temporária do atual
    subprocess.Popen([str(exe)], cwd=str(Path(exe).parent), close_fds=True, creationflags=flags, env=env)
