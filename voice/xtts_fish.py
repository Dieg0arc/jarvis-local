import os, sys, time
os.environ.setdefault("COQUI_TOS_AGREED", "1")  # el usuario aceptó la licencia no comercial (CPML) para uso personal
import torch
from TTS.api import TTS
here=os.path.dirname(os.path.abspath(__file__))
PH=["Buenos días, señor. Hoy tiene tres tareas pendientes y una reunión a las cuatro de la tarde.",
    "Con gusto. Le propongo empezar por la más urgente, y después hacemos una pausa.",
    "Estoy bien, gracias por preguntar. ¿En qué le puedo ayudar?"]
t0=time.time(); tts=TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("mps"); print("carga",round(time.time()-t0,1))
refs=[f"{here}/ref-fish/fish-1.wav",f"{here}/ref-fish/fish-2.wav"]
for i,p in enumerate(PH,1):
    t=time.time()
    tts.tts_to_file(text=p,speaker_wav=refs,language="es",file_path=f"{here}/pruebas/xtts-fish-{i}.wav",temperature=0.5,repetition_penalty=5.0)
    print(i,round(time.time()-t,1),"s")
