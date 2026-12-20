# Jarvis (fork) — mensagens por WhatsApp e Telegram, sempre com permissão.
# Autor: Ápio Carniello e Silva
# Empresa: Marion
# Projeto original: Jarvis, de Mateus Miranda (mateusmirandaia/jarvis) — licença MIT.
"""Ferramentas de mensagens: WhatsApp e Telegram.

Seguem a regra de seguranca do Jarvis: nada e enviado automaticamente sem
o senhor autorizar. O WhatsApp apenas ABRE a conversa pronta no navegador;
quem clica em Enviar e o senhor. O Telegram envia via Bot API (precisa de
token configurado).
"""

from __future__ import annotations

import logging
import os
import subprocess
import webbrowser
from dataclasses import dataclass
from typing import ClassVar
from urllib.parse import quote

import requests

logger = logging.getLogger(__name__)

MSG_WHATS_ABRIR = "WhatsApp Web aberto com a mensagem pronta. Voce so precisa clicar em Enviar."
MSG_WHATS_SEM_NUMERO = "Senhor, diga o numero de telefone (com DDD e codigo do pais, ex.: 5511999999999)."
MSG_WHATS_SEM_TEXTO = "Senhor, diga o texto da mensagem."
MSG_TELEGRAM_SEM_CONFIG = (
    "Senhor, o Telegram nao esta configurado. Defina JARVIS_TELEGRAM_TOKEN e "
    "JARVIS_TELEGRAM_CHAT_ID (variaveis de ambiente ou .env)."
)
MSG_TELEGRAM_ENVIADO = "Mensagem enviada no Telegram, senhor."
MSG_TELEGRAM_FALHA = "Senhor, nao consegui enviar a mensagem no Telegram."
MSG_SEM_NUMERO = "Senhor, informe o numero de telefone para o WhatsApp."


@dataclass
class MessagingTools:
    """Envio de mensagens por WhatsApp e Telegram."""

    TOOL_NAMES: ClassVar[tuple[str, ...]] = (
        "whatsapp_preparar",
        "telegram_enviar",
    )

    def __init__(self) -> None:
        self._token = os.environ.get("JARVIS_TELEGRAM_TOKEN", "")
        self._chat_id = os.environ.get("JARVIS_TELEGRAM_CHAT_ID", "")

    # -------------------------------------------------------------- whatsapp
    def whatsapp_preparar(self, numero: str, texto: str) -> str:
        """Prepara uma mensagem no WhatsApp Web (abre o navegador pronta para enviar).

        Nao envia sozinho: o senhor deve clicar em Enviar no navegador.

        Args:
            numero: telefone com DDD e codigo do pais, ex.: 5511999999999.
            texto: mensagem a preparar.
        """
        numero = (numero or "").strip()
        texto = (texto or "").strip()
        if not numero:
            return MSG_WHATS_SEM_NUMERO
        if not texto:
            return MSG_WHATS_SEM_TEXTO
        # Remove espacos, tracos, parenteses do numero.
        limpo = "".join(c for c in numero if c.isdigit() or c == "+")
        if not limpo:
            return MSG_WHATS_SEM_NUMERO
        url = f"https://wa.me/{limpo}?text={quote(texto)}"
        try:
            webbrowser.open(url)
            logger.info("whatsapp preparado: %s", url)
            return MSG_WHATS_ABRIR
        except Exception as exc:  # noqa: BLE001
            logger.exception("falha ao abrir o WhatsApp")
            return f"Senhor, nao consegui abrir o WhatsApp Web ({exc})."

    # -------------------------------------------------------------- telegram
    def telegram_enviar(self, texto: str) -> str:
        """Envia uma mensagem pelo Telegram (Bot API).

        Precisa de JARVIS_TELEGRAM_TOKEN e JARVIS_TELEGRAM_CHAT_ID configurados.

        Args:
            texto: mensagem a enviar.
        """
        texto = (texto or "").strip()
        if not texto:
            return "Senhor, diga o texto da mensagem."
        if not self._token or not self._chat_id:
            return MSG_TELEGRAM_SEM_CONFIG
        try:
            resp = requests.post(
                f"https://api.telegram.org/bot{self._token}/sendMessage",
                json={"chat_id": self._chat_id, "text": texto, "parse_mode": "HTML"},
                timeout=15,
            )
            if resp.status_code == 200:
                logger.info("telegram enviado com sucesso")
                return MSG_TELEGRAM_ENVIADO
            logger.warning("telegram falhou: HTTP %s %s", resp.status_code, resp.text[:200])
            return MSG_TELEGRAM_FALHA
        except Exception as exc:  # noqa: BLE001
            logger.exception("erro ao enviar telegram")
            return f"{MSG_TELEGRAM_FALHA} ({exc})"
