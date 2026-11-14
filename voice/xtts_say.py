"""Habla en español con el timbre de Jarvis (XTTS v2, local). Uso: xtts_say.py "texto" salida.wav [mps]"""
import os, sys, time
os.environ.setdefault("COQUI_TOS_AGREED", "1")   # el usuario aceptó la licencia no comercial (CPML) para uso personal
import torch
from TTS.api import TTS

here = os.path.dirname(os.path.abspath(__file__))
text, out = sys.argv[1], sys.argv[2]
device = "mps" if (len(sys.argv) > 3 and sys.argv[3] == "mps") else "cpu"
t0 = time.time()
tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device)
t1 = time.time()
tts.tts_to_file(text=text, speaker_wav=os.path.join(here, "ref/jarvis_ref.wav"), language="es", file_path=out)
print(f"carga {t1-t0:.1f}s, voz {time.time()-t1:.1f}s en {device}")
