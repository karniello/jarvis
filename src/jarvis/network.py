# Jarvis (fork) — detecção de internet para alternância online/offline.
# Autor: Ápio Carniello e Silva
# Empresa: Marion
# Projeto original: Jarvis, de Mateus Miranda (mateusmirandaia/jarvis) — licença MIT.
"""Detecção de conexão com a internet.

Permite ao Jarvis escolher automaticamente entre o modo online (Gemini) e o
modo local (Ollama) com base na presença de conexão.
"""

from __future__ import annotations

import socket
import time

_HOSTS = (
    ("1.1.1.1", 53),      # Cloudflare DNS
    ("8.8.8.8", 53),      # Google DNS
    ("208.67.222.222", 53),  # OpenDNS
)
_TIMEOUT_S = 2.0


def tem_internet(timeout_s: float = _TIMEOUT_S) -> bool:
    """True se conseguir estabelecer conexão TCP com ao menos um DNS público."""
    for host, porta in _HOSTS:
        try:
            with socket.create_connection((host, porta), timeout=timeout_s):
                return True
        except OSError:
            continue
    return False


def aguardar_internet(timeout_total_s: float = 30.0, passo_s: float = 2.0) -> bool:
    """Espera internet aparecer. Devolve True se conectou antes do prazo."""
    prazo = time.monotonic() + timeout_total_s
    while time.monotonic() < prazo:
        if tem_internet():
            return True
        time.sleep(passo_s)
    return tem_internet()
