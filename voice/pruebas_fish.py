import os,sys
D=os.path.expanduser("~/Projects/openjarvis-local/voice/pruebas")
items=[("Original de Fish Audio (la que te gusta)",["original-fish.mp3"],"Frase larga con los tres párrafos."),]
for name,pre in [("Clon local 1 (XTTS)","xtts-fish"),("Clon local 2 (Chatterbox)","chatterbox-fish")]:
    fs=[f"{pre}-{i}.wav" for i in (1,2,3) if os.path.exists(f"{D}/{pre}-{i}.wav")]
    if fs: items.append((name,fs,"Tres frases cortas."))
cards="".join(f'<section><h2>{n}</h2><p>{d}</p><div class="au">'+"".join(f'<audio controls preload="none" src="{f}"></audio>' for f in fs)+'</div></section>' for n,fs,d in items)
open(f"{D}/fish.html","w").write(f'''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Voz de Fish</title>
<style>body{{margin:0;background:#0b1020;color:#e8edf7;font:16px/1.5 -apple-system,system-ui,sans-serif;padding:24px 16px;max-width:720px;margin-inline:auto}}h1{{font-size:26px}}section{{background:#141b30;border-radius:16px;padding:16px;margin:0 0 14px}}h2{{margin:0;font-size:18px;color:#38d9ff}}p{{color:#93a0bd;margin:4px 0 10px}}.au{{display:flex;flex-wrap:wrap;gap:8px}}audio{{height:36px;flex:1 1 200px;min-width:0}}</style>
<h1>La voz de Fish, en tu Mac</h1><p>Compara el original con las copias que corren sin internet. Dime cuál se parece más y qué le falta.</p>{cards}</html>''')
print(len(items))
