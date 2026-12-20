"""Ferramentas de REA (engenharia reversa de aplicativos) do Jarvis.

Estas acoes permitem:
- Analisar executaveis e bibliotecas (informacoes basicas, strings, cabeca PE).
- Desmontar/ler codigo Python (.pyc via dis, .py fonte).
- Criar NOVOS aplicativos Python em diretorios novos (apenas nas pastas pessoais).
- Listar aplicativos ja criados pelo Jarvis.

Tudo respeita o PathGuard (pastas protegidas nunca sao tocadas) e as permissoes.
Nunca executa codigo alheio: so le e gera arquivos de texto/codigo.
"""

from __future__ import annotations

import dis
import importlib.util
import logging
import marshal
import os
import struct
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import ClassVar

from jarvis.tools.security import (
    CaminhoRecusado,
    PathGuard,
    check_syntax,
    is_secret,
)

logger = logging.getLogger(__name__)

# Pasta onde os aplicativos gerados pelo Jarvis ficam (dentro dos documentos do usuario).
REA_PASTA_APPS = "aplicativos_jarvis"

MSG_SEM_PERMISSAO = "Senhor, a engenharia reversa esta desligada nas permissoes."
MSG_ARQUIVO_NAO_ENCONTRADO = "Senhor, nao encontrei esse arquivo."
MSG_NAO_E_EXE = "Esse arquivo nao parece um executavel ou biblioteca Windows valido."
MSG_CRIADO = "Aplicativo '{nome}' criado em {caminho}."


class REATools:
    """Engenharia reversa e criacao de aplicativos."""

    TOOL_NAMES: ClassVar[tuple[str, ...]] = (
        "rea_listar_modulos",
        "rea_analisar_arquivo",
        "rea_extrair_strings",
        "rea_descompilar_python",
        "rea_criar_aplicativo",
        "rea_listar_aplicativos",
    )

    def __init__(self, guard: PathGuard) -> None:
        self._guard = guard

    # -------------------------------------------------------------- listar modulos
    def rea_listar_modulos(self) -> str:
        """Lista os modulos de engenharia reversa disponíveis e o que cada um faz."""
        linhas = [
            "Modulos de REA disponíveis (engenharia reversa de aplicativos):",
            "- rea_analisar_arquivo: informaçoes basicas de um executavel/biblioteca.",
            "- rea_extrair_strings: texto legível dentro de um binario.",
            "- rea_descompilar_python: desmonta bytecode .pyc ou le fonte .py.",
            "- rea_criar_aplicativo: cria um novo aplicativo Python em diretorio novo.",
            "- rea_listar_aplicativos: lista aplicativos ja criados pelo Jarvis.",
            "",
            "Segurança: so le arquivos, nunca executa nada alheio. "
            "Novos aplicativos so sao criados nas suas pastas pessoais.",
        ]
        return "\n".join(linhas)

    # -------------------------------------------------------------- analisar arquivo
    def rea_analisar_arquivo(self, caminho: str) -> str:
        """Analisa um executável ou biblioteca e devolve informações básicas.

        Args:
            caminho: caminho do arquivo a analisar.
        """
        try:
            path = self._guard.resolve(caminho)
        except CaminhoRecusado as exc:
            return str(exc)

        if not path.is_file():
            return MSG_ARQUIVO_NAO_ENCONTRADO

        if is_secret(path):
            return "Senhor, nao analiso arquivos de senha ou chave."

        try:
            dados = path.read_bytes()
        except Exception as exc:  # noqa: BLE001
            logger.exception("erro ao ler arquivo para REA")
            return "Senhor, nao consegui ler esse arquivo."

        tamanho = len(dados)
        assinatura = dados[:2]

        info = [
            f"Arquivo: {path.name}",
            f"Caminho: {path}",
            f"Tamanho: {tamanho} bytes",
        ]

        if assinatura == b"MZ":
            info.append("Tipo: executavel ou biblioteca Windows (PE, cabecalho MZ).")
            # Tenta ler o offset do cabealho PE (em 0x3C, 4 bytes little-endian).
            if tamanho > 0x40:
                pe_offset = struct.unpack_from("<I", dados, 0x3C)[0]
                if pe_offset + 24 <= tamanho:
                    pe_sig = dados[pe_offset : pe_offset + 4]
                    if pe_sig == b"PE\x00\x00":
                        # COFF header: Machine (2u) em pe_offset+4, Numero de secoes (2u) em +6.
                        machine = struct.unpack_from("<H", dados, pe_offset + 4)[0]
                        secoes = struct.unpack_from("<H", dados, pe_offset + 6)[0]
                        maquinas = {
                            0x14C: "Intel 386 ou compatível (x86)",
                            0x8664: "x64 (AMD64)",
                            0xAA64: "ARM64",
                        }
                        info.append(f"Maquina: {maquinas.get(machine, f'0x{machine:04X}')}")
                        info.append(f"Secoes: {secoes}")
                        # Optional header magic em pe_offset+24.
                        if pe_offset + 28 <= tamanho:
                            magic = struct.unpack_from("<H", dados, pe_offset + 24)[0]
                            tipo_pe = {0x10B: "PE32", 0x20B: "PE32+"}.get(
                                magic, f"0x{magic:04X}"
                            )
                            info.append(f"Formato PE: {tipo_pe}")
        elif assinatura == b"PK":
            info.append("Tipo: arquivo ZIP (possivelmente um aplicativo Python empacotado, .whl, .egg...).")
        elif dados[:1] == b"\x7f" and dados[1:4] == b"ELF":
            info.append("Tipo: executavel Linux (ELF).")
        elif dados.startswith(b"#!/usr/bin/env python") or dados.startswith(b"#!python"):
            info.append("Tipo: script Python.")
        else:
            info.append("Tipo: nao identificado (binario generico).")

        return "\n".join(info)

    # -------------------------------------------------------------- extrair strings
    def rea_extrair_strings(self, caminho: str, min_len: int = 4) -> str:
        """Extrai strings legíveis de um arquivo binário.

        Args:
            caminho: caminho do arquivo.
            min_len: tamanho mínimo da string (padrão 4).
        """
        try:
            path = self._guard.resolve(caminho)
        except CaminhoRecusado as exc:
            return str(exc)

        if not path.is_file():
            return MSG_ARQUIVO_NAO_ENCONTRADO

        try:
            dados = path.read_bytes()
        except Exception as exc:  # noqa: BLE001
            logger.exception("erro ao ler arquivo para extrair strings")
            return "Senhor, nao consegui ler esse arquivo."

        if len(dados) > 50_000_000:
            return "Arquivo muito grande para extrair strings (limite 50 MB)."

        strings: list[str] = []
        atual: list[int] = []
        for byte in dados:
            if 32 <= byte <= 126:
                atual.append(byte)
            else:
                if len(atual) >= min_len:
                    strings.append(bytes(atual).decode("ascii", errors="replace"))
                atual = []
        if len(atual) >= min_len:
            strings.append(bytes(atual).decode("ascii", errors="replace"))

        if not strings:
            return f"Nenhuma string legível (min {min_len} caracteres) encontrada em {path.name}."

        # Mostra as primeiras 40 strings, filtrando lixo comum.
        interesse = [s for s in strings if len(s) >= max(min_len, 5)][:40]
        if not interesse:
            interesse = strings[:40]

        linhas = [f"Strings encontradas em {path.name} (primeiras {len(interesse)}):"]
        linhas.extend(f"  - {s}" for s in interesse)
        if len(strings) > len(interesse):
            linhas.append(f"  ... e mais {len(strings) - len(interesse)} strings.")
        return "\n".join(linhas)

    # -------------------------------------------------------------- descompilar python
    def rea_descompilar_python(self, caminho: str) -> str:
        """Lê ou desmonta código Python.

        - .py: devolve as primeiras linhas do fonte.
        - .pyc: desmonta o bytecode com o módulo dis.

        Args:
            caminho: caminho do arquivo Python.
        """
        try:
            path = self._guard.resolve(caminho)
        except CaminhoRecusado as exc:
            return str(exc)

        if not path.is_file():
            return MSG_ARQUIVO_NAO_ENCONTRADO

        sufixo = path.suffix.lower()

        if sufixo == ".py":
            try:
                texto = path.read_text(encoding="utf-8", errors="replace")
            except Exception as exc:  # noqa: BLE001
                logger.exception("erro ao ler fonte Python")
                return "Senhor, nao consegui ler esse arquivo Python."
            linhas = texto.splitlines()
            trecho = "\n".join(linhas[:60])
            sobrou = len(linhas) - 60
            extra = f"\n... ({sobrou} linha(s) a mais)" if sobrou > 0 else ""
            return f"Fonte de {path.name} (primeiras 60 linhas):\n{trecho}{extra}"

        if sufixo == ".pyc":
            try:
                dados = path.read_bytes()
            except Exception as exc:  # noqa: BLE001
                logger.exception("erro ao ler pyc")
                return "Senhor, nao consegui ler esse arquivo .pyc."
            # Pyc tem cabecalho de 16 bytes (Python 3.7+): magic(4) + flags(4) + timestamp(4) + tamanho(4).
            codigo = None
            if len(dados) > 16:
                try:
                    codigo = marshal.loads(dados[16:])
                except Exception:
                    codigo = None
            if codigo is None:
                return "Nao consegui ler o bytecode desse .pyc."
            saida: list[str] = []
            for instrucao in dis.get_instructions(codigo):
                saida.append(
                    f"{instrucao.opname:20} {instrucao.argrepr}"
                )
            if not saida:
                return f"O .pyc {path.name} nao contem instrucoes desmontaveis."
            treco = "\n".join(saida[:80])
            sobrou = len(saida) - 80
            extra = f"\n... ({sobrou} instrucao(oes) a mais)" if sobrou > 0 else ""
            return f"Desmontagem de {path.name} (primeiras 80 instrucoes):\n{treco}{extra}"

        return f"Formato '{sufixo}' não suportado para descompilação Python. Use .py ou .pyc."

    # -------------------------------------------------------------- criar aplicativo
    def rea_criar_aplicativo(self, nome: str, tipo: str = "cli") -> str:
        """Cria um NOVO aplicativo Python em um diretório novo.

        O aplicativo é criado dentro da pasta de documentos do usuário, numa subpasta
        ``aplicativos_jarvis/<nome>``. Nunca sobrescreve nada existente.

        Args:
            nome: nome do aplicativo (vira o nome da pasta e do arquivo principal).
            tipo: tipo do aplicativo ("cli" para linha de comando, "gui" para janela Tkinter).
        """
        try:
            documentos = self._guard.user_folders()["documentos"]
        except Exception as exc:  # noqa: BLE001
            logger.exception("erro ao achar pasta de documentos")
            return "Senhor, nao achei a pasta de Documentos para criar o aplicativo."

        # Nome seguro para pasta/arquivo.
        seguro = "".join(c for c in str(nome) if c.isalnum() or c in ("-", "_")).strip()
        if not seguro:
            return "Senhor, dê um nome válido ao aplicativo (somente letras, números, hífen ou sublinhado)."

        pasta_app = documentos / REA_PASTA_APPS / seguro
        if pasta_app.exists():
            return f"Já existe um aplicativo chamado '{seguro}'. Escolha outro nome."

        tipo_normalizado = (tipo or "cli").lower().strip()
        if tipo_normalizado not in ("cli", "gui"):
            tipo_normalizado = "cli"

        try:
            pasta_app.mkdir(parents=True, exist_ok=True)

            if tipo_normalizado == "gui":
                codigo = self._codigo_gui(seguro)
                extensao = ".py"
            else:
                codigo = self._codigo_cli(seguro)
                extensao = ".py"

            arquivo_principal = pasta_app / f"{seguro}{extensao}"
            arquivo_principal.write_text(codigo, encoding="utf-8")

            # Arquivo README simples dentro da pasta.
            readme = pasta_app / "LEIAME.md"
            readme.write_text(
                f"# {seguro}\n\nAplicativo criado pelo Jarvis (engenharia reversa / criacao de apps).\n"
                f"\nTipo: {tipo_normalizado}\n"
                f"\nPara executar: `python {seguro}{extensao}`\n",
                encoding="utf-8",
            )

            return MSG_CRIADO.format(nome=seguro, caminho=pasta_app)
        except CaminhoRecusado as exc:
            return str(exc)
        except Exception as exc:  # noqa: BLE001
            logger.exception("erro ao criar aplicativo")
            return f"Senhor, nao consegui criar o aplicativo '{seguro}'."

    # -------------------------------------------------------------- listar aplicativos
    def rea_listar_aplicativos(self) -> str:
        """Lista os aplicativos ja criados pelo Jarvis."""
        try:
            documentos = self._guard.user_folders()["documentos"]
        except Exception as exc:  # noqa: BLE001
            logger.exception("erro ao achar pasta de documentos")
            return "Senhor, nao achei a pasta de Documentos."

        raiz = documentos / REA_PASTA_APPS
        if not raiz.is_dir():
            return "Nenhum aplicativo foi criado pelo Jarvis ainda."

        apps: list[str] = []
        for pasta in sorted(raiz.iterdir()):
            if pasta.is_dir():
                principal = next((p for p in pasta.iterdir() if p.suffix == ".py"), None)
                apps.append(f"- {pasta.name}" + (f"  (apro: {principal.name})" if principal else ""))

        if not apps:
            return "A pasta de aplicativos existe, mas está vazia."
        return "Aplicativos criados pelo Jarvis:\n" + "\n".join(apps)

    # -------------------------------------------------------------- codigos gerados
    @staticmethod
    def _codigo_cli(nome: str) -> str:
        return f'''"""Aplicativo {nome} criado pelo Jarvis (linha de comando)."""

import sys


def main() -> None:
    print("=== {nome} ===")
    print("Aplicativo criado pelo Jarvis.")
    print("Escreva 'sair' para encerrar.")
    while True:
        try:
            comando = input("> ").strip()
        except EOFError:
            break
        if not comando:
            continue
        if comando.lower() in ("sair", "exit", "quit"):
            print("Até logo!")
            break
        print(f"Recebi: {comando}")


if __name__ == "__main__":
    main()
'''

    @staticmethod
    def _codigo_gui(nome: str) -> str:
        return f'''"""Aplicativo {nome} criado pelo Jarvis (janela Tkinter)."""

import tkinter as tk
from tkinter import ttk


def main() -> None:
    root = tk.Tk()
    root.title("{nome}")
    root.geometry("400x300")

    ttk.Label(root, text="{nome}").pack(pady=20)
    ttk.Label(root, text="Aplicativo criado pelo Jarvis.").pack()

    def ao_clicar():
        lbl.config(text="Botão pressionado!")

    ttk.Button(root, text="Clique aqui", command=ao_clicar).pack(pady=10)
    lbl = ttk.Label(root, text="")
    lbl.pack()

    root.mainloop()


if __name__ == "__main__":
    main()
'''
