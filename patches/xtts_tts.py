"""Adaptador: la voz clonada de Jarvis (servidor XTTS local) como voz de OpenJarvis.

Para activarlo hay que copiar este archivo a OpenJarvis/src/openjarvis/speech/ y
añadir "xtts_tts" a la lista de módulos de speech/__init__.py. Luego, en config.toml:
    [speech]
    tts_backend = "xtts"
El servidor XTTS (voice/xtts_server.py) debe ser alcanzable desde donde corra OpenJarvis.
Licencia de XTTS: solo uso NO comercial.
"""

from __future__ import annotations

import json
import os
import urllib.request
import wave
from io import BytesIO
from typing import List

from openjarvis.core.registry import TTSRegistry
from openjarvis.speech.tts import TTSBackend, TTSResult

_URL = os.environ.get("XTTS_URL", "http://host.docker.internal:5005")


@TTSRegistry.register("xtts")
class XTTSBackend(TTSBackend):
    """Voz «jarvis en español» clonada en local con XTTS v2 (devuelve WAV)."""

    backend_id = "xtts"

    def synthesize(self, text: str, *, voice_id: str = "", speed: float = 1.0,
                   output_format: str = "mp3") -> TTSResult:
        req = urllib.request.Request(
            f"{_URL}/say",
            data=json.dumps({"text": text}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=60) as r:
            audio = r.read()
        with wave.open(BytesIO(audio)) as w:  # XTTS siempre responde WAV
            seconds = w.getnframes() / float(w.getframerate())
            rate = w.getframerate()
        # Aviso: el formato real es WAV aunque se pida otro.
        return TTSResult(audio=audio, format="wav", duration_seconds=seconds,
                         voice_id="jarvis-es", sample_rate=rate)

    def available_voices(self) -> List[str]:
        return ["jarvis-es"]

    def health(self) -> bool:
        try:
            with urllib.request.urlopen(f"{_URL}/health", timeout=3) as r:
                return r.status == 200
        except Exception:
            return False
