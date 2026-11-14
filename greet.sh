#!/bin/bash
# Saludo de Jarvis: lee tus Recordatorios y muestra "Buenos dias, senor" con tus tareas.
# No usa el modelo de IA: la lista sale directo de tus datos, asi siempre es correcta.
#
# Uso: ./greet.sh           -> muestra la ventana
#      ./greet.sh --print   -> solo imprime el texto en la terminal (para probar)
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
cd "$(dirname "$0")"

./export_reminders.sh >/dev/null

MSG="$(python3 - <<'PY'
import re
import datetime

now = datetime.datetime.now()
hoy = now.date()
dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
h = now.hour
saludo = "Buenos días" if h < 12 else ("Buenas tardes" if h < 19 else "Buenas noches")

tareas = []
with open("vault/recordatorios.md", encoding="utf-8") as f:
    for linea in f:
        m = re.match(r"- \[( |x)\] (.*)$", linea.rstrip("\n"))
        if not m or m.group(1) == "x":
            continue
        texto = re.sub(r" \[id:[^\]]*\]$", "", m.group(2))
        due = None
        d = re.search(r" \(vence: (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})\)", texto)
        if d:
            due = datetime.datetime.strptime(d.group(1) + " " + d.group(2), "%Y-%m-%d %H:%M")
            texto = texto.replace(d.group(0), "")
        alta = " (prioridad: alta)" in texto
        texto = re.sub(r" \(prioridad: (alta|media|baja)\)", "", texto)
        texto = re.sub(r" - notas: .*$", "", texto)
        tareas.append((texto.strip(), due, alta))

vencidas = [t for t in tareas if t[1] and t[1].date() < hoy]
para_hoy = [t for t in tareas if t[1] and t[1].date() == hoy]
proximas = [t for t in tareas if t[1] and t[1].date() > hoy]
sin_fecha = [t for t in tareas if not t[1]]

def fmt_fecha(dt):
    return f"{dt.day} de {meses[dt.month - 1]}"

def bullet(t, extra=""):
    marca = " (prioridad alta)" if t[2] else ""
    return f"  • {t[0]}{extra}{marca}"

out = [f"{saludo}, señor.",
       f"Hoy es {dias[hoy.weekday()]} {hoy.day} de {meses[hoy.month - 1]}.", ""]

n = len(tareas)
if n == 0:
    out.append("No tiene tareas pendientes. Disfrute el día.")
else:
    out.append(f"Tiene {n} tarea pendiente:" if n == 1 else f"Tiene {n} tareas pendientes:")
    if vencidas:
        out += ["", "Vencidas:"] + [bullet(t, f" (venció el {fmt_fecha(t[1])})") for t in vencidas]
    if para_hoy:
        out += ["", "Para hoy:"] + [bullet(t, f" (a las {t[1].strftime('%H:%M')})") for t in para_hoy]
    if proximas:
        out += ["", "Próximas:"] + [bullet(t, f" (el {fmt_fecha(t[1])})") for t in sorted(proximas, key=lambda x: x[1])]
    if sin_fecha:
        out += ["", "Sin fecha:"] + [bullet(t) for t in sin_fecha]

print("\n".join(out))
PY
)"

if [ "${1:-}" = "--print" ]; then
  printf '%s\n' "$MSG"
  exit 0
fi

BTN="$(osascript - "$MSG" <<'APPLESCRIPT'
on run argv
	try
		set r to display dialog (item 1 of argv) with title "Jarvis" buttons {"Cerrar", "Abrir Jarvis"} default button "Abrir Jarvis" cancel button "Cerrar" with icon note giving up after 600
		return button returned of r
	on error
		return "Cerrar"
	end try
end run
APPLESCRIPT
)"

if [ "$BTN" = "Abrir Jarvis" ]; then
  ./start_jarvis.sh
fi
