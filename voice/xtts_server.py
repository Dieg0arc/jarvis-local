"""Servidor local de voz de Jarvis: habla en español con el timbre de Jarvis (XTTS v2).
Solo escucha en 127.0.0.1. Se apaga solo cuando se cierra la app que lo arrancó.
  GET  /health            -> "ok" cuando el modelo ya cargó
  POST /say {"text": "…"} -> audio WAV
"""
import gc, json, os, resource, sys, tempfile, threading, time, warnings
os.environ.setdefault("COQUI_TOS_AGREED", "1")   # el usuario aceptó la licencia no comercial (CPML) para uso personal
warnings.filterwarnings("ignore")
import torch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from TTS.api import TTS

here = os.path.dirname(os.path.abspath(__file__))
port = int(sys.argv[1]) if len(sys.argv) > 1 else 5005
parent = os.getppid()
# UNA sola voz en toda la app: la de Ultron (Álvaro). Las frases fijas suenan con el audio original de Álvaro y todo lo
# demás con este clon local, hecho con esas mismas frases (ref-ultron/). Medido con el codificador de voz de XTTS:
# el clon se parece a Álvaro 0,74, igual que otra frase real de Álvaro (0,73); el clon de Fish daba 0,14 (otra persona).
# Antes (14-nov): la voz de Fish Audio «jarvis en español» (ref-fish/), que queda como respaldo si faltan las de Álvaro.
ultron = [os.path.join(here, "ref-ultron", n) for n in ("ultron-1.wav", "ultron-2.wav")]
fish = [os.path.join(here, "ref-fish", n) for n in ("fish-1.wav", "fish-2.wav")]
refs = ([f for f in ultron if os.path.exists(f)] or [f for f in fish if os.path.exists(f)]
        or [os.path.join(here, "ref/jarvis_ref.wav")])
latents = None
lock = threading.Lock()
ready = threading.Event()
tts = None

def synth(text, path):
    # El timbre se calcula una sola vez al cargar; cada frase solo gasta tiempo en generar la voz.
    import numpy as np
    from scipy.io import wavfile
    model = tts.synthesizer.tts_model
    out = model.inference(text, "es", latents[0], latents[1], temperature=0.5, repetition_penalty=5.0)
    wav = np.asarray(out["wav"], dtype=np.float32)
    wavfile.write(path, 24000, (np.clip(wav, -1, 1) * 32767).astype(np.int16))
    # La memoria de la tarjeta gráfica se hinchaba hasta ~9 GB: se devuelve después de cada frase.
    del out, wav
    gc.collect()
    if torch.backends.mps.is_available(): torch.mps.empty_cache()

def load():
    global tts, latents
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device)
    latents = tts.synthesizer.tts_model.get_conditioning_latents(audio_path=refs)
    with tempfile.TemporaryDirectory() as d:        # calentamiento: la primera frase siempre es la más lenta
        synth("Buenos días, señor.", os.path.join(d, "w.wav"))
    ready.set()

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body=b"", ctype="text/plain"):
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path == "/health": self._send(200 if ready.is_set() else 503, b"ok" if ready.is_set() else b"loading")
        else: self._send(404)
    def do_POST(self):
        if self.path != "/say" or not ready.is_set(): return self._send(503)
        try:
            text = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))["text"].strip()[:600]
            if not text: return self._send(400)
            with lock, tempfile.TemporaryDirectory() as d:
                p = os.path.join(d, "o.wav"); synth(text, p)
                self._send(200, open(p, "rb").read(), "audio/wav")
            # Red de seguridad: si aun así crece demasiado, se cierra y la app lo vuelve a abrir.
            if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1073741824 > 5.0: os._exit(0)
        except Exception as e:
            self._send(500, str(e).encode())

def watch_parent():
    while True:
        time.sleep(3)
        if os.getppid() != parent: os._exit(0)

threading.Thread(target=watch_parent, daemon=True).start()
threading.Thread(target=load, daemon=True).start()
ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
