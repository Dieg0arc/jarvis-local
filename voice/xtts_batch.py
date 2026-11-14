import os, sys, time
os.environ.setdefault("COQUI_TOS_AGREED", "1")
import torch, warnings
warnings.filterwarnings("ignore")
from TTS.api import TTS
here = os.path.dirname(os.path.abspath(__file__))
out = sys.argv[1]
device = sys.argv[2] if len(sys.argv) > 2 else "cpu"
t0 = time.time()
tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device)
print(f"carga {time.time()-t0:.1f}s en {device}", flush=True)
phrases = {
 "a": "Buenos días, señor.",
 "b": "Tiene doce tareas pendientes.",
 "c": "¿Empezamos con el proyecto de inglés?",
 "d": "Buenos días, señor. Tiene doce tareas pendientes. ¿Empezamos con el proyecto de inglés?",
}
for k, t in phrases.items():
    t1 = time.time()
    tts.tts_to_file(text=t, speaker_wav=os.path.join(here, "ref/jarvis_ref.wav"), language="es",
                    file_path=f"{out}/x-{device}-{k}.wav", temperature=0.5, repetition_penalty=5.0)
    print(k, f"{time.time()-t1:.1f}s", flush=True)
