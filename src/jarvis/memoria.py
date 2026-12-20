# Jarvis (fork) — memória de conversa salva localmente.
# Autor: Ápio Carniello e Silva
# Empresa: Marion
# Projeto original: Jarvis, de Mateus Miranda (mateusmirandaia/jarvis) — licença MIT.
"""Memoria de conversa do Jarvis.

Armazena localmente (sem internet) tudo o que o senhor e o Jarvis conversaram,
para que ele lembre de pedidos anteriores, preferencias e contexto.

Estrutura (em ``memoria.json`` na pasta do usuario):

    {
      "versao": 1,
      "turnos": [
        {
          "id": "uuid",
          "quando": "2026-12-15T10:30:00",
          "modo": "local",          // local | texto | orb
          "usuario": "que horas sao?",
          "jarvis": "Sao dez e meia, senhor.",
          "acoes": ["current_time"], // ferramentas executadas
          "resumo": "Consulta de hora"
        }
      ],
      "fatos": {                   // fatos soltos que o Jarvis aprendeu
        "nome_usuario": "Apio",
        "cidade": "Sao Paulo",
        "fone": "sim"
      }
    }

Sozinho, o modulo grava e le. A IA (Ollama/Gemini) recebe o historico recente
no system prompt para manter o contexto da conversa.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

MAX_TURNOS = 200  # nao deixa o arquivo crescer para sempre
HISTORICO_RECENTE = 10  # quantos turnos mandamos para a IA no prompt

MEMORIA_NOME = "memoria.json"


def _pasta_usuario() -> Path:
    from jarvis import armazenamento

    return armazenamento.pasta_usuario()


class Memoria:
    """Grava e le turnos de conversa e fatos do usuario."""

    def __init__(self, caminho: Path | None = None) -> None:
        self._caminho = caminho or (_pasta_usuario() / MEMORIA_NOME)
        self._dados: dict[str, Any] = self._carregar()

    # ------------------------------------------------------------------ persistência
    def _carregar(self) -> dict[str, Any]:
        try:
            if not self._caminho.is_file():
                return {"versao": 1, "turnos": [], "fatos": {}}
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
            if not isinstance(bruto, dict) or "turnos" not in bruto:
                return {"versao": 1, "turnos": [], "fatos": {}}
            turnos = bruto.get("turnos", [])
            if not isinstance(turnos, list):
                turnos = []
            fatos = bruto.get("fatos", {})
            if not isinstance(fatos, dict):
                fatos = {}
            return {"versao": bruto.get("versao", 1), "turnos": turnos, "fatos": fatos}
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("nao consegui ler memoria (%s), começando do zero", exc)
            return {"versao": 1, "turnos": [], "fatos": {}}

    def _salvar(self) -> None:
        try:
            self._caminho.parent.mkdir(parents=True, exist_ok=True)
            texto = json.dumps(self._dados, ensure_ascii=False, indent=2)
            self._caminho.write_text(texto, encoding="utf-8")
        except OSError as exc:
            logger.warning("nao consegui salvar memoria: %s", exc)

    # ------------------------------------------------------------------ turnos
    def gravar_turno(
        self,
        usuario: str,
        jarvis: str,
        modo: str = "local",
        acoes: list[str] | None = None,
        resumo: str = "",
    ) -> str:
        """Adiciona um turno (pergunta + resposta) e devolve o id dele."""
        turno = {
            "id": str(uuid.uuid4())[:8],
            "quando": datetime.now().isoformat(timespec="seconds"),
            "modo": modo,
            "usuario": usuario,
            "jarvis": jarvis,
            "acoes": acoes or [],
            "resumo": resumo,
        }
        self._dados["turnos"].append(turno)
        # Corta os mais antigos se passou do limite.
        if len(self._dados["turnos"]) > MAX_TURNOS:
            self._dados["turnos"] = self._dados["turnos"][-MAX_TURNOS:]
        self._salvar()
        return turno["id"]

    def historico_recente(self, n: int = HISTORICO_RECENTE) -> list[dict[str, Any]]:
        """Devolve os ``n`` ultimos turnos, do mais antigo para o mais novo."""
        return list(self._dados["turnos"][-n:])

    def contexto_para_ia(self, n: int = HISTORICO_RECENTE) -> str:
        """Monta um texto curto do historico recente para colocar no prompt da IA."""
        turnos = self.historico_recente(n)
        if not turnos:
            return "Nao ha conversa anterior ainda."
        linhas: list[str] = []
        for t in turnos:
            linhas.append(f"Sr.: {t['usuario']}")
            linhas.append(f"Jarvis: {t['jarvis']}")
            if t.get("acoes"):
                linhas.append(f"  (acoes: {', '.join(t['acoes'])})")
        return "\n".join(linhas)

    # ------------------------------------------------------------------ fatos
    def get_fato(self, chave: str, padrao: Any = None) -> Any:
        return self._dados["fatos"].get(chave, padrao)

    def set_fato(self, chave: str, valor: Any) -> None:
        self._dados["fatos"][chave] = valor
        self._salvar()

    def listar_fatos(self) -> dict[str, Any]:
        return dict(self._dados["fatos"])

    def resumo_memoria(self) -> str:
        """Frase curta resumindo o que o Jarvis lembra (para falar em voz)."""
        total = len(self._dados["turnos"])
        fatos = self._dados["fatos"]
        if total == 0 and not fatos:
            return "Ainda nao temos historico de conversas, senhor."
        partes = [f"ja conversamos {total} vez{'es' if total != 1 else ''}"]
        if fatos:
            chaves = ", ".join(list(fatos)[:5])
            partes.append(f"e anotei: {chaves}")
        return "Senhor, " + " e ".join(partes) + "."


# Instancia unica (criada sob demanda).
_memoria: Memoria | None = None


def memoria() -> Memoria:
    """Devolve a instancia unica da memoria (lazy)."""
    global _memoria
    if _memoria is None:
        _memoria = Memoria()
    return _memoria
