#!/bin/bash
# Exporta listas de Recordatorios de Apple a un archivo Markdown.
# Solo lectura: no modifica tus recordatorios.
#
# Uso: ./export_reminders.sh                 -> lee las listas de lists.txt (una por linea)
#      ./export_reminders.sh Lista1 Lista2   -> exporta solo esas listas
#
# Cada tarea queda en UNA linea y termina con su identificador: [id:x-apple-reminder://...]
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
OUT_DIR="$HERE/vault"
OUT="$OUT_DIR/recordatorios.md"
mkdir -p "$OUT_DIR"

LISTS=()
if [ "$#" -gt 0 ]; then
  LISTS=("$@")
elif [ -f "$HERE/lists.txt" ]; then
  while IFS= read -r l || [ -n "$l" ]; do
    [ -n "$l" ] && LISTS+=("$l")
  done < "$HERE/lists.txt"
fi
if [ "${#LISTS[@]}" -eq 0 ]; then
  echo "No hay listas: escribe sus nombres en lists.txt (una por linea)." >&2
  exit 1
fi

TMP="$(mktemp "$OUT_DIR/.recordatorios.XXXXXX")"
trap 'rm -f "$TMP"' EXIT

{
  echo "# Recordatorios"
  echo "Actualizado: $(date '+%Y-%m-%d %H:%M')"
  echo
  echo "Solo tareas pendientes. Fecha de vencimiento, prioridad, notas e identificador si existen."
  echo
} > "$TMP"

for LIST in "${LISTS[@]}"; do
  echo "## Lista: $LIST" >> "$TMP"
  osascript - "$LIST" >> "$TMP" <<'APPLESCRIPT' || { echo "No pude leer la lista '$LIST' (¿existe? ¿diste permiso a Recordatorios?)." >&2; exit 1; }
on pad(n)
	return text -2 thru -1 of ("0" & n)
end pad

on iso(d)
	return (year of d as string) & "-" & pad(month of d as integer) & "-" & pad(day of d) & " " & pad(hours of d) & ":" & pad(minutes of d)
end iso

-- Aplana saltos de linea para que cada tarea ocupe una sola linea.
on flat(t)
	set AppleScript's text item delimiters to {linefeed, return}
	set parts to text items of t
	set AppleScript's text item delimiters to " ⏎ "
	set t2 to parts as text
	set AppleScript's text item delimiters to ""
	return t2
end flat

on run argv
	set listName to item 1 of argv
	-- Cada campo se pide UNA vez para todas las tareas pendientes, directamente sobre el
	-- filtro. Pedirlos tarea por tarea es lentisimo (Recordatorios repite el filtro).
	tell application "Reminders"
		set lst to first list whose name is listName
		if (count of (reminders of lst whose completed is false)) is 0 then return ""
		set ns to name of (reminders of lst whose completed is false)
		set ds to due date of (reminders of lst whose completed is false)
		set ps to priority of (reminders of lst whose completed is false)
		set bs to body of (reminders of lst whose completed is false)
		set ids to id of (reminders of lst whose completed is false)
	end tell
	set out to ""
	repeat with i from 1 to (count of ns)
		set line_ to "- [ ] " & my flat(item i of ns)
		set d to item i of ds
		if d is not missing value then set line_ to line_ & " (vence: " & my iso(d) & ")"
		set p to item i of ps
		if p is 1 then set line_ to line_ & " (prioridad: alta)"
		if p is 5 then set line_ to line_ & " (prioridad: media)"
		if p is 9 then set line_ to line_ & " (prioridad: baja)"
		set b to item i of bs
		if b is not missing value then set line_ to line_ & " - notas: " & my flat(b)
		set line_ to line_ & " [id:" & (item i of ids) & "]"
		set out to out & line_ & linefeed
	end repeat
	return out
end run
APPLESCRIPT
  echo >> "$TMP"
done

# Reemplazo atomico: el archivo final nunca queda a medias.
mv "$TMP" "$OUT"
trap - EXIT
chmod 644 "$OUT"
echo "Exportado (${#LISTS[@]} lista(s)): $OUT"
