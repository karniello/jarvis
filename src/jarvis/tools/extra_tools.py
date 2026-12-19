# Jarvis (fork) — ferramentas extras: calendário, brilho, captura de tela, info do sistema.
# Autor: Ápio Carniello e Silva
# Empresa: Marion
# Projeto original: Jarvis, de Mateus Miranda (mateusmirandaia/jarvis) — licença MIT.
"""Ferramentas extras do Jarvis: calendario, brilho, captura de tela, info do sistema.

Estas acoes tambem respeitam as permissoes (tudo comeca desligado) e o PathGuard.
"""

from __future__ import annotations

import ctypes
import logging
import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import ClassVar

from jarvis.os_integration import windows
from jarvis.tools.security import CaminhoRecusado, PathGuard, check_syntax, is_secret

logger = logging.getLogger(__name__)

MSG_SEM_CALENDARIO = "Senhor, nao consegui acessar o calendario do Windows."
MSG_BRILHO = "Senhor, nao consegui ajustar o brilho da tela."
MSG_CAPTURA = "Senhor, tirei um print da tela e salvei em {caminho}."
MSG_INFO = (
    "Sistema: {sistema}, processador: {processador}, memoria: {memoria} GB, "
    "disco livre: {disco_livre} GB em {disco}."
)


class ExtraTools:
    """Acoes extras do sistema (fora da lista original do Jarvis)."""

    TOOL_NAMES: ClassVar[tuple[str, ...]] = (
        "calendario_proximos",
        "ajustar_brilho",
        "capturar_tela",
        "info_sistema",
    )

    def __init__(self, guard: PathGuard) -> None:
        self._guard = guard

    # -------------------------------------------------------------- calendario
    def calendario_proximos(self, horas: int = 24) -> str:
        """Lista os proximos eventos do calendario do Windows (Calendario/Outlook).

        Args:
            horas: quantas horas a frente procurar (padrao 24).
        """
        try:
            # Usa o PowerShell para acessar o calendario do Windows via COM/Outlook.
            # Se nao houver Outlook ou eventos, devolve mensagem simples.
            cmd = (
                f"$outlook = New-Object -ComObject Outlook.Application; "
                f"$namespace = $outlook.GetNamespace('MAPI'); "
                f"$pasta = $namespace.GetDefaultFolder(9); "  # 9 = olFolderCalendar
                f"$agora = Get-Date; "
                f"$limite = $agora.AddHours({horas}); "
                f"$eventos = $pasta.Items | Where-Object {{ $_.Start -ge $agora -and $_.Start -le $limite }}; "
                f"$eventos | Sort-Object Start | Select-Object Subject, Start, Location | "
                f"Format-Table -AutoSize | Out-String -Width 200"
            )
            resultado = subprocess.run(
                ["powershell", "-NoProfile", "-Command", cmd],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if resultado.returncode != 0:
                logger.warning("calendario falhou: %s", resultado.stderr[:200])
                return MSG_SEM_CALENDARIO
            texto = resultado.stdout.strip()
            if not texto or "Subject" not in texto:
                return f"Nao ha eventos nos proximos {horas} horas, senhor."
            linhas = [l for l in texto.splitlines() if l.strip()]
            return " | ".join(linhas[:8])
        except Exception as exc:  # noqa: BLE001
            logger.exception("erro ao ler calendario")
            return MSG_SEM_CALENDARIO

    # -------------------------------------------------------------- brilho
    def ajustar_brilho(self, nivel: int) -> str:
        """Ajusta o brilho da tela (0 a 100).

        Args:
            nivel: porcentagem de brilho.
        """
        try:
            nivel = max(0, min(100, int(nivel)))
            # Usa PowerShell com WMI para ajustar brilho (funciona na maioria dos notebooks).
            cmd = (
                f"$monitores = Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods; "
                f"foreach ($m in $monitores) {{ $m.WmiSetBrightness(1, {nivel}) }}"
            )
            resultado = subprocess.run(
                ["powershell", "-NoProfile", "-Command", cmd],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if resultado.returncode == 0:
                return f"Brilho ajustado para {nivel} porcento, senhor."
            return MSG_BRILHO
        except Exception as exc:  # noqa: BLE001
            logger.exception("erro ao ajustar brilho")
            return MSG_BRILHO

    # -------------------------------------------------------------- captura de tela
    def capturar_tela(self, nome: str = "print") -> str:
        """Tira uma captura de tela (print) e salva em Imagens.

        Args:
            nome: nome base do arquivo (sem espacos).
        """
        if not windows.IS_WINDOWS:
            return "Esta acao so funciona no Windows."
        try:
            # Nome seguro do arquivo.
            seguro = "".join(c for c in str(nome) if c.isalnum() or c in ("-", "_")).strip()
            if not seguro:
                seguro = "print"
            pasta_imagens = self._guard.user_folders()["imagens"]
            if not pasta_imagens.is_dir():
                pasta_imagens = Path.home() / "Pictures"
                pasta_imagens.mkdir(parents=True, exist_ok=True)
            arquivo = pasta_imagens / f"{seguro}_{datetime.now():%Y%m%d_%H%M%S}.png"
            # Usa PowerShell + .NET para capturar a tela.
            cmd = (
                f"Add-Type -AssemblyName System.Windows.Forms; "
                f"$tela = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds; "
                f"$bmp = New-Object System.Drawing.Bitmap($tela.Width, $tela.Height); "
                f"$grafico = [System.Drawing.Graphics]::FromImage($bmp); "
                f"$grafico.CopyFromScreen($tela.Location, [System.Drawing.Point]::Empty, $tela.Size); "
                f"$bmp.Save('{arquivo}', [System.Drawing.Imaging.ImageFormat]::Png); "
                f"$grafico.Dispose(); $bmp.Dispose()"
            )
            resultado = subprocess.run(
                ["powershell", "-NoProfile", "-Command", cmd],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if resultado.returncode == 0 and arquivo.exists():
                return MSG_CAPTURA.format(caminho=arquivo)
            logger.warning("captura falhou: %s", resultado.stderr[:200])
            return "Senhor, nao consegui tirar o print da tela."
        except Exception as exc:  # noqa: BLE001
            logger.exception("erro ao capturar tela")
            return "Senhor, nao consegui tirar o print da tela."

    # -------------------------------------------------------------- info do sistema
    def info_sistema(self) -> str:
        """Informacoes do computador: sistema, processador, memoria e disco livre."""
        try:
            import platform

            sistema = platform.system()
            release = platform.release()
            processador = platform.processor() or "nao identificado"
            # Memoria total via PowerShell (mais confiavel no Windows).
            cmd_mem = (
                "$mem = Get-CimInstance Win32_PhysicalMemory | Measure-Object Capacity -Sum; "
                "[math]::Round($mem.Sum / 1GB, 1)"
            )
            mem_result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", cmd_mem],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            memoria = mem_result.stdout.strip() if mem_result.returncode == 0 else "?"
            # Disco livre da unidade C:.
            disco = Path("C:\\")
            livre = disco.stat().st_dev  # apenas para nao dar erro; usamos shutil
            import shutil

            uso = shutil.disk_usage("C:\\")
            disco_livre_gb = round(uso.free / (1024**3), 1)
            return MSG_INFO.format(
                sistema=f"{sistema} {release}",
                processador=processador,
                memoria=memoria,
                disco_livre=disco_livre_gb,
                disco="C:",
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("erro ao obter info do sistema")
            return "Senhor, nao consegui obter as informacoes do sistema."
