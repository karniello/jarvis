# Jarvis (fork) — modo local 100% offline (Ollama + Whisper + Piper).
# Autor: Ápio Carniello e Silva
# Empresa: Marion
# Projeto original: Jarvis, de Mateus Miranda (mateusmirandaia/jarvis) — licença MIT.
"""Jarvis em modo LOCAL: sem internet, sem chave do Google.

Três peças rodam no seu proprio computador:

- Ouvir: faster-whisper (transforma sua fala em texto, offline)
- Pensar: Ollama com Qwen/Llama (entende o pedido e escolhe a ferramenta)
- Falar: Piper TTS (transforma a resposta em voz, offline)

Tudo fica na sua maquina. Nada sai para a nuvem.
"""

from __future__ import annotations

import asyncio
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING

from jarvis.assistants import buffer_fala
from jarvis.assistants.audio import MIC_MIME_TYPE, SPEAKER_RATE, AudioIO
from jarvis.assistants.observer import AssistantObserver, NullObserver, pcm_level
from jarvis.errors import (
    SemRespostaError,
    tipo_de_queda,
)
from jarvis.memoria import memoria
from jarvis.persona import build_system_prompt
from jarvis.tools import permissoes as regras
from jarvis.tools import tela_tools

if TYPE_CHECKING:
    from jarvis.config import Settings
    from jarvis.tools import ToolRegistry

logger = logging.getLogger(__name__)

# ---------- configuracao do modo local ----------
# Modelo do Ollama para "pensar" (escolher ferramentas e responder).
DEFAULT_OLLAMA_MODEL = "qwen2.5:3b"
# Modelo do Whisper para "ouvir" (tiny = rapido e leve, base = mais preciso).
DEFAULT_WHISPER_MODEL = "base"
# Voz do Piper para "falar" (portugues brasileiro).
DEFAULT_PIPER_VOZ = "pt_BR-faber-medium"
# Timeout para chamadas ao Ollama (segundos).
OLLAMA_TIMEOUT_S = 60.0
# Silencio (ms) que encerra a fala do usuario no modo local.
LOCAL_SILENCE_MS = 600
# Maximo de acoes por pedido.
MAX_ACOES_POR_PEDIDO = 8
MSG_ACOES_DEMAIS = (
    "Acao nao executada: foram pedidas acoes demais de uma vez. Faça uma de cada vez e so o "
    "que o senhor pediu."
)
TERMINAL_MAX_CHARS = 300
ECHO_GAP_S = 0.2
PLAYBACK_SLICE_BYTES = 2_048
SILENCIO_GRACA_S = 0.02
SILENCIO_FATIA_BYTES = buffer_fala.bytes_de_ms(20)
MIC_LEVEL_FACTOR = 0.6
# Voz off-line: avisa quando o Ollama nao responde.
OLLAMA_OFFLINE = (
    "Senhor, o Ollama nao esta respondendo. Verifique se ele esta rodando (ollama serve) "
    "e se o modelo esta baixado."
)
OLLAMA_MODELO_NAO_ENCONTRADO = (
    "Senhor, nao achei o modelo '{modelo}' no Ollama. Baixe com: ollama pull {modelo}"
)

# ---------- comandos para iniciar o Ollama automaticamente ----------
OLLAMA_CMD = "ollama"
OLLAMA_SERVE_ARGS = ["serve"]


class LocalAssistant:
    """Assistente 100% local: Whisper + Ollama + Piper, sem internet."""

    def __init__(
        self,
        settings: Settings,
        registry: ToolRegistry,
        observer: AssistantObserver | None = None,
    ) -> None:
        self.settings = settings
        self.registry = registry
        self.observer: AssistantObserver = observer or NullObserver()
        self.audio: AudioIO | None = None
        self.speaking = False
        self._geracao = 0
        self._sobra = b""
        self._audio_queue: asyncio.Queue[bytes] = asyncio.Queue()
        self._tool_tasks: set[asyncio.Task[None]] = set()
        self._clock = time.monotonic
        self._loop: asyncio.AbstractEventLoop | None = None
        self._sessao_ativa = False
        # Instancias lazy (criadas so quando necessario).
        self._whisper = None
        self._piper = None
        self._ollama_base = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
        self._ollama_modelo = getattr(settings, "local_ollama_model", DEFAULT_OLLAMA_MODEL)
        self._whisper_modelo = getattr(settings, "local_whisper_model", DEFAULT_WHISPER_MODEL)
        self._piper_voz = getattr(settings, "local_piper_voz", DEFAULT_PIPER_VOZ)
        # Pastas de dados para modelos do Whisper e do Piper.
        self._pasta_modelos = Path.home() / ".cache" / "jarvis" / "modelos"
        self._pasta_modelos.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------------------- inicio
    async def run(self) -> None:
        """Loop principal do modo local: ouvir -> pensar -> falar, sem internet."""
        self._loop = asyncio.get_running_loop()
        try:
            self.audio = AudioIO()
        except BaseException:
            logger.exception("nao consegui abrir o audio")
            raise
        try:
            _print_safe("Jarvis modo LOCAL (sem internet). Fale! Ctrl+C para sair.")
            self._notify("on_state", "listening")
            await self._run_loop()
        finally:
            try:
                self.audio.close()
            except Exception:  # noqa: BLE001
                logger.debug("falha ao fechar o audio", exc_info=True)
            await self._fechar_piper()

    async def _run_loop(self) -> None:
        """Ouve microfone, transcreve, manda ao Ollama, executa acoes, fala a resposta."""
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self._ouvir())
            tasks.create_task(self._falar())

    # -------------------------------------------------------------- ouvir (Whisper)
    async def _ouvir(self) -> None:
        """Lê o microfone, acumula blocos de audio e transcreve com Whisper quando ha silencio."""
        assert self.audio is not None
        await self._mic_call(self.audio.open_mic)
        try:
            buffer_bytes = bytearray()
            ultimo_som = self._clock()
            while True:
                data = await self._mic_call(self.audio.read_mic)
                if mudo_ativo():
                    data = bytes(len(data))
                nivel = pcm_level(data) * MIC_LEVEL_FACTOR
                self._notify("on_level", nivel)
                buffer_bytes.extend(data)
                # Detecta simples "tem audio ou nao" pela energia do bloco.
                if nivel > 0.02:
                    ultimo_som = self._clock()
                # Se passou do silencio sem audio, transcreve o que acumulou.
                agora = self._clock()
                if agora - ultimo_som > LOCAL_SILENCE_MS / 1000 and len(buffer_bytes) > 1000:
                    bloco = bytes(buffer_bytes)
                    buffer_bytes = bytearray()
                    ultimo_som = agora
                    texto = await self._transcrever(bloco)
                    if texto and texto.strip():
                        await self._processar(texto.strip())
        finally:
            try:
                self.audio.close_mic()
            except Exception:  # noqa: BLE001
                logger.debug("falha ao fechar o microfone", exc_info=True)

    def _whisper_instancia(self):
        """Cria (ou reusa) o modelo Whisper. Baixa na primeira vez se precisar."""
        if self._whisper is not None:
            return self._whisper
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            logger.error("faster-whisper nao instalado: pip install faster-whisper")
            raise RuntimeError("faster-whisper nao esta instalado") from exc
        modelo = self._pasta_modelos / f"whisper-{self._whisper_modelo}"
        _print_safe(f"(Baixando modelo Whisper '{self._whisper_modelo}' na primeira vez…)")
        self._whisper = WhisperModel(
            self._whisper_modelo,
            device="cpu",
            compute_type="int8",
            download_root=str(self._pasta_modelos),
        )
        return self._whisper

    async def _transcrever(self, audio_pcm: bytes) -> str:
        """Transcreve um bloco de PCM 16kHz mono em texto (Portugues)."""
        try:
            modelo = self._whisper_instancia()
        except Exception as exc:  # noqa: BLE001
            logger.error("erro ao iniciar Whisper: %s", exc)
            return ""
        # faster-whisper espera numpy array float32 ou caminho de arquivo.
        import numpy as np

        # PCM 16-bit little-endian -> float32 -1..1
        amostras = np.frombuffer(audio_pcm, dtype=np.int16).astype(np.float32) / 32768.0
        segmentos, _info = modelo.transcribe(
            amostras,
            language="pt",
            vad_filter=True,
            beam_size=1,
        )
        texto = " ".join(seg.text for seg in segmentos).strip()
        logger.debug("whisper ouviu: %r", texto)
        return texto

    # -------------------------------------------------------------- pensar (Ollama)
    async def _processar(self, texto_usuario: str) -> None:
        """Manda o texto ao Ollama, executa as acoes escolhidas e fala a resposta."""
        self._notify("on_state", "thinking")
        self._notify("on_transcript", "voce", texto_usuario)
        try:
            resposta_texto, chamadas = await self._perguntar_ollama(texto_usuario)
        except Exception as exc:  # noqa: BLE001
            logger.exception("erro ao falar com o Ollama")
            await self._dizer(OLLAMA_OFFLINE)
            self._notify("on_state", "listening")
            return
        if not resposta_texto and not chamadas:
            await self._dizer("Senhor, nao entendi. Pode repetir?")
            self._notify("on_state", "listening")
            return
        # Executa acoes em paralelo (nao bloqueia a fala).
        for chamada in chamadas[:MAX_ACOES_POR_PEDIDO]:
            task = asyncio.create_task(self._executar_acao(chamada))
            self._tool_tasks.add(task)
            task.add_done_callback(self._tool_tasks.discard)
        if len(chamadas) > MAX_ACOES_POR_PEDIDO:
            await self._dizer(MSG_ACOES_DEMAIS)
        # Fala a resposta de texto do modelo (se houver).
        if resposta_texto.strip():
            await self._dizer(resposta_texto)
        self._notify("on_state", "listening")
        # Grava o turno na memoria (acao de fogo e esquece: se falhar, nao derruba o assistente).
        try:
            acoes_nomes = [str(c.get("nome", "")) for c in chamadas]
            mem = memoria()
            mem.gravar_turno(
                usuario=texto_usuario,
                jarvis=resposta_texto or "",
                modo="local",
                acoes=acoes_nomes,
                resumo=resposta_texto[:80],
            )
        except Exception:  # noqa: BLE001 - memoria nunca pode parar o Jarvis
            logger.exception("falha ao gravar turno na memoria")

    async def _perguntar_ollama(
        self, texto_usuario: str
    ) -> tuple[str, list[dict[str, object]]]:
        """Envia o pedido ao Ollama e devolve (texto da resposta, lista de chamadas de ferramenta).

        Usa a API de chat do Ollama com ``tools`` (function calling). O modelo responde
        em texto e pode pedir chamadas de funcao. Nao usamos streaming para manter simples
        e confiavel no modo local.
        """
        import requests

        base_prompt = build_system_prompt(
            self.registry.guard.user_folders(),
            self.registry.app_names,
            getattr(self.settings, "user_name", ""),
        )
        # Adiciona o historico recente da memoria ao system prompt para a IA lembrar
        # do que ja conversamos.
        mem = memoria()
        historico = mem.contexto_para_ia()
        fatos = mem.listar_fatos()
        fatos_texto = ""
        if fatos:
            pares = [f"{k}={v}" for k, v in fatos.items()]
            fatos_texto = "\nFATOS QUE O SENHOR JA ME CONTOU: " + "; ".join(pares) + "."
        system_prompt = (
            base_prompt
            + "\n\nHISTORICO RECENTE DA CONVERSA (para manter contexto, nao repita):\n"
            + historico
            + fatos_texto
        )
        # Monta a lista de ferramentas no formato que o Ollama entende.
        ferramentas = []
        for func in self.registry.functions:
            nome = getattr(func, "__name__", "acao")
            doc = getattr(func, "__doc__", "") or ""
            ferramentas.append(
                {
                    "type": "function",
                    "function": {
                        "name": nome,
                        "description": doc.strip().splitlines()[0] if doc else nome,
                        "parameters": {
                            "type": "object",
                            "properties": {},
                            "required": [],
                        },
                    },
                }
            )
        mensagens = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": texto_usuario},
        ]
        payload = {
            "model": self._ollama_modelo,
            "messages": mensagens,
            "tools": ferramentas if ferramentas else None,
            "stream": False,
            "options": {"temperature": 0.3, "num_predict": 512},
        }
        # Remove tools se vazio (Ollama reclama de null).
        if not ferramentas:
            payload.pop("tools")

        loop = self._loop
        resposta = await asyncio.to_thread(
            requests.post,
            f"{self._ollama_base}/api/chat",
            json=payload,
            timeout=OLLAMA_TIMEOUT_S,
        )
        resposta.raise_for_status()
        dados = resposta.json()
        mensagem = dados.get("message", {})
        texto = mensagem.get("content", "") or ""
        chamadas: list[dict[str, object]] = []
        for chamada in mensagem.get("tool_calls", []) or []:
            funcao = chamada.get("function", {})
            chamadas.append(
                {
                    "nome": funcao.get("name", ""),
                    "argumentos": funcao.get("arguments", {}) or {},
                }
            )
        return texto, chamadas

    # -------------------------------------------------------------- executar acoes
    async def _executar_acao(self, chamada: dict[str, object]) -> None:
        """Executa uma acao da lista fechada e notifica o observador."""
        nome = str(chamada.get("nome", ""))
        args = chamada.get("argumentos", {})
        if not isinstance(args, dict):
            args = {}
        try:
            func = self.registry.get(nome)
        except Exception:  # noqa: BLE001
            logger.exception("falha ao procurar a acao %s", nome)
            func = None
        if func is None:
            logger.warning("acao nao permitida pedida pelo modelo: %s", nome)
            self._notify_tool(nome, ok=False)
            return
        try:
            resultado = await asyncio.wait_for(
                asyncio.to_thread(func, **args),
                timeout=20.0,
            )
        except TimeoutError:
            logger.error("acao %s passou do tempo maximo", nome)
            self._notify_tool(nome, ok=False)
            return
        except Exception as error:  # noqa: BLE001
            logger.exception("acao %s falhou", nome)
            self._notify_tool(nome, ok=False)
            return
        self._notify_tool(nome, ok=not str(resultado).startswith("ERRO:"))
        logger.info("acao %s terminou: %r", nome, str(resultado)[:200])

    # -------------------------------------------------------------- falar (Piper TTS)
    def _piper_instancia(self):
        """Cria (ou reusa) o sintetizador Piper."""
        if self._piper is not None:
            return self._piper
        try:
            from piper import PiperVoice
        except ImportError as exc:
            logger.error("piper-tts nao instalado: pip install piper-tts")
            raise RuntimeError("piper-tts nao esta instalado") from exc
        # Procura o modelo .onnx da voz em cache ou baixa.
        caminho_onnx = self._pasta_modelos / f"piper-{self._piper_voz}.onnx"
        if not caminho_onnx.exists():
            _print_safe(f"(Baixando voz Piper '{self._piper_voz}' na primeira vez…)")
            self._baixar_piper_voz(caminho_onnx)
        self._piper = PiperVoice.load(str(caminho_onnx))
        return self._piper

    def _baixar_piper_voz(self, destino: Path) -> None:
        """Baixa o modelo .onnx da voz do Piper do repositorio oficial (rhyasspy/piper-voices)."""
        import requests

        # URL base das voces do Piper (repositorio oficial).
        nome_arquivo = f"{self._piper_voz}.onnx"
        url = (
            f"https://github.com/rhasspy/piper-voices/raw/master/v1/pt_BR/"
            f"{self._piper_voz}/{nome_arquivo}"
        )
        try:
            with requests.get(url, stream=True, timeout=120) as resp:
                resp.raise_for_status()
                destino.parent.mkdir(parents=True, exist_ok=True)
                with destino.open("wb") as f:
                    for bloco in resp.iter_content(chunk_size=8192):
                        f.write(bloco)
            logger.info("voz Piper baixada: %s", destino)
        except Exception as exc:  # noqa: BLE001
            logger.exception("falha ao baixar a voz Piper")
            raise RuntimeError(f"nao consegui baixar a voz Piper: {exc}") from exc

    async def _dizer(self, texto: str) -> None:
        """Gera o audio com Piper e coloca na fila para tocar."""
        if not texto.strip():
            return
        self.speaking = True
        self._notify("on_state", "speaking")
        try:
            voz = self._piper_instancia()
            # Piper gera bytes de audio (WAV PCM). Extraimos apenas os dados PCM.
            import io
            import wave

            buffer_wav = io.BytesIO()
            with wave.open(buffer_wav, "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)  # 16-bit
                wav.setframerate(SPEAKER_RATE)
                for audio_bytes in voz.synthesize(texto):
                    wav.writeframes(audio_bytes)
            buffer_wav.seek(0)
            with wave.open(buffer_wav, "rb") as wav:
                ncanais = wav.getnchannels()
                largura = wav.getsampwidth()
                taxa = wav.getframerate()
                total = wav.getnframes() * ncanais * largura
                dados = wav.readframes(total)
            # Se nao for mono 16-bit 24kHz, vamos simplificar: enviar direto (Piper ja sai assim).
            for inicio in range(0, len(dados), PLAYBACK_SLICE_BYTES):
                fatia = dados[inicio : inicio + PLAYBACK_SLICE_BYTES]
                await self.audio_queue.put(fatia)
                await asyncio.sleep(0)  # cede a vez
        finally:
            self.speaking = False
            self._notify("on_state", "listening")

    async def _falar(self) -> None:
        """Toca o audio da fila no alto-falante."""
        assert self.audio is not None
        await self._speaker_call(self.audio.open_speaker)
        pendente: bytes | None = None
        geracao_fala = self._geracao
        try:
            while True:
                if pendente is not None:
                    data, pendente = pendente, None
                else:
                    data = await self.audio_queue.get()
                if not self.speaking or self._geracao != geracao_fala:
                    self.speaking = True
                    geracao_fala = self._geracao
                    self._notify("on_state", "speaking")
                    partes = [data]
                else:
                    partes = [data]
                await self._tocar_partes(partes)
                while self.audio_queue.empty():
                    pendente, faltou = await self._aguardar_audio(ECHO_GAP_S)
                    if pendente is None or self._geracao != geracao_fala or not faltou:
                        break
                    partes = [pendente]
                    pendente = None
                    await self._tocar_partes(partes)
                if pendente is None and not self.audio_queue.empty():
                    continue
                if pendente is not None and self._geracao == geracao_fala:
                    continue
                self.speaking = False
                self._sobra = b""
                self._notify("on_level", 0.0)
                self._notify("on_state", "listening")
        finally:
            try:
                self.audio.close_speaker()
            except Exception:  # noqa: BLE001
                logger.debug("falha ao fechar o alto-falante", exc_info=True)

    async def _tocar_partes(self, partes: list[bytes]) -> None:
        geracao = self._geracao
        for parte in partes:
            if self._geracao != geracao:
                return
            dados = self._alinhar(parte)
            await self._play(dados, geracao)

    def _alinhar(self, data: bytes) -> bytes:
        inteiro, self._sobra = buffer_fala.alinhar(self._sobra, data)
        return inteiro

    async def _play(self, data: bytes, geracao: int | None = None) -> None:
        assert self.audio is not None
        if geracao is None:
            geracao = self._geracao
        for start in range(0, len(data), PLAYBACK_SLICE_BYTES):
            if self._geracao != geracao:
                return
            piece = data[start : start + PLAYBACK_SLICE_BYTES]
            self._notify("on_level", pcm_level(piece))
            await self._speaker_call(self.audio.write_speaker, piece)

    async def _aguardar_audio(self, limite_s: float) -> tuple[bytes | None, bool]:
        if limite_s <= 0:
            return (
                None if self.audio_queue.empty() else self.audio_queue.get_nowait(),
                False,
            )
        assert self.audio is not None
        prazo = self._clock() + limite_s
        faltou = False
        while True:
            restante = prazo - self._clock()
            if restante <= 0:
                return None, faltou
            try:
                data = await asyncio.wait_for(
                    self.audio_queue.get(), min(SILENCIO_GRACA_S, restante)
                )
            except asyncio.TimeoutError:
                await self._speaker_call(self.audio.write_speaker, bytes(SILENCIO_FATIA_BYTES))
                faltou = True
                continue
            return data, faltou

    async def _fechar_piper(self) -> None:
        """Fecha o sintetizador Piper (se carregado)."""
        self._piper = None

    # -------------------------------------------------------------- utilitarios
    async def _mic_call(self, func):
        try:
            return await asyncio.to_thread(func)
        except Exception as error:
            raise

    async def _speaker_call(self, func, *args):
        try:
            return await asyncio.to_thread(func, *args)
        except Exception as error:
            raise

    def _notify(self, method: str, *args) -> None:
        callback = getattr(self.observer, method, None)
        if callback is None:
            return
        try:
            callback(*args)
        except Exception:  # noqa: BLE001
            logger.debug("observador falhou em %s", method, exc_info=True)

    def _notify_tool(self, nome: str, ok: bool) -> None:
        self._notify("on_tool", nome, ok)


def _print_safe(texto: str) -> None:
    try:
        print(texto)
    except Exception:  # noqa: BLE001
        logger.debug("nao consegui escrever no terminal", exc_info=True)


def mudo_ativo() -> bool:
    """Verifica se o botao de mudo esta ativo (reaproveita o modulo mudo do Jarvis)."""
    try:
        from jarvis import mudo

        return mudo.ativo()
    except Exception:  # noqa: BLE001
        return False
