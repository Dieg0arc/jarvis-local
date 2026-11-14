import json, subprocess, sys, time, urllib.request, wave, os
OUT = os.path.expanduser("~/Projects/openjarvis-local/voice/pruebas")
PH = ["Buenos días, señor. Hoy tiene tres tareas pendientes y una reunión a las cuatro de la tarde.",
      "Con gusto. Le propongo empezar por la más urgente, y después hacemos una pausa.",
      "Estoy bien, gracias por preguntar. ¿En qué le puedo ayudar?"]
def sysvoice(name, i, p):
    f=f"{OUT}/{name}-{i}.aiff"; subprocess.run(["say","-v",name_map[name],"-r","165","-o",f,p],check=True)
    subprocess.run(["afconvert","-f","WAVE","-d","LEI16",f,f"{OUT}/{name}-{i}.wav"],check=True); os.remove(f)
name_map={"sis-reed":"Reed (Español (México))","sis-eddy":"Eddy (Español (México))"}
def piper(model, name, i, p):
    subprocess.run([os.path.expanduser("~/Projects/openjarvis-local/voice/venv/bin/piper"),"-m",f"{os.path.expanduser('~/Projects/openjarvis-local/voice/models')}/{model}.onnx","--length-scale","1.1","-f",f"{OUT}/{name}-{i}.wav"],input=p.encode(),check=True,capture_output=True)
def xtts(name,i,p):
    r=urllib.request.Request("http://127.0.0.1:5005/say",json.dumps({"text":p}).encode(),{"Content-Type":"application/json"})
    open(f"{OUT}/{name}-{i}.wav","wb").write(urllib.request.urlopen(r,timeout=120).read())
which=sys.argv[1]
if which=="kokoro":
    from kokoro_onnx import Kokoro
    import soundfile as sf
    k=Kokoro(os.path.expanduser("~/Projects/openjarvis-local/voice/kokoro/kokoro-v1.0.onnx"),os.path.expanduser("~/Projects/openjarvis-local/voice/kokoro/voices-v1.0.bin"))
    for v in ["em_alex","em_santa"]:
        for i,p in enumerate(PH,1):
            t=time.time(); s,sr=k.create(p,voice=v,speed=0.92,lang="es"); sf.write(f"{OUT}/kokoro-{v}-{i}.wav",s,sr); print(v,i,round(time.time()-t,1),"s")
else:
    for i,p in enumerate(PH,1):
        t=time.time()
        if which=="sis":
            for n in name_map: sysvoice(n,i,p)
        elif which=="piper":
            piper("es_ES-davefx-medium","piper-davefx",i,p); piper("es_MX-claude-high","piper-claude",i,p)
        elif which=="xtts": xtts("xtts-jarvis",i,p)
        print(which,i,round(time.time()-t,1),"s")
