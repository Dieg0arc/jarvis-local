#!/usr/bin/env python3
"""Escribe en Apple Recordatorios con barandillas de seguridad.

Lee UNA orden en JSON por la entrada estandar y responde con JSON.

Acciones:
  create      {"action":"create","list":"Jarvis-pruebas","title":"...","due":"2026-11-14 17:00",
               "priority":"alta|media|baja|ninguna","notes":"..."}      (due, priority y notes opcionales)
  complete    {"action":"complete","id":"x-apple-reminder://..."}
  uncomplete  {"action":"uncomplete","id":"..."}
  update      {"action":"update","id":"...","title":"...","due":"2026-11-14 17:00" | "" (quitar la fecha),
               "priority":"...","notes":"..."}                          (solo se cambian los campos presentes)
  undo        {"action":"undo"}                                         (revierte el ultimo cambio registrado)

Barandillas:
  - Solo escribe en las listas de writable_lists.txt.
  - NO borra tareas del usuario. Unica excepcion: "undo" de una tarea que este mismo script creo.
  - Cada cambio queda en changes.log con los valores anteriores.
  - Tras escribir vuelve a leer la tarea y verifica que quedo como se pidio.
Compatible con Python 3.9+.
"""
import datetime
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WRITABLE_FILE = os.path.join(HERE, "writable_lists.txt")
LOG_FILE = os.path.join(HERE, "changes.log")

SEP = "\x1f"
ID_RE = re.compile(r"^x-apple-reminder://[0-9A-Fa-f-]{36}$")
DUE_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")
PRIO = {"alta": 1, "media": 5, "baja": 9, "ninguna": 0}
PRIO_NAME = {v: k for k, v in PRIO.items()}

PRELUDE = """
on pad(n)
	return text -2 thru -1 of ("0" & n)
end pad

on iso(d)
	return (year of d as string) & "-" & pad(month of d as integer) & "-" & pad(day of d) & " " & pad(hours of d) & ":" & pad(minutes of d)
end iso

on parseDate(s)
	set y to (text 1 thru 4 of s) as integer
	set mo to (text 6 thru 7 of s) as integer
	set dd to (text 9 thru 10 of s) as integer
	set hh to (text 12 thru 13 of s) as integer
	set mi to (text 15 thru 16 of s) as integer
	set d to current date
	set day of d to 1
	set year of d to y
	set month of d to mo
	set day of d to dd
	set hours of d to hh
	set minutes of d to mi
	set seconds of d to 0
	return d
end parseDate
"""

GET_SCRIPT = PRELUDE + """
on run argv
	set rid to item 1 of argv
	tell application "Reminders"
		-- UNA sola consulta con todas las propiedades (pedirlas una a una tarda ~3 s cada una).
		set pr to properties of (reminder id rid)
		set d to due date of pr
		set ds to ""
		if d is not missing value then set ds to my iso(d)
		set b to body of pr
		if b is missing value then set b to ""
		set sep to (ASCII character 31)
		return (name of pr) & sep & ds & sep & (priority of pr as string) & sep & b & sep & (completed of pr as string) & sep & (name of (container of pr))
	end tell
end run
"""

def set_script(fields):
    """Genera UNA sola orden 'set properties' con solo los campos pedidos (mucho mas rapido que
    una orden por campo). Quitar una fecha no existe a proposito: macOS no lo permite."""
    parts = []
    if "title" in fields:
        parts.append("name:(item 3 of argv)")
    if "due" in fields:
        parts.append("due date:(my parseDate(item 5 of argv))")
    if "priority" in fields:
        parts.append("priority:((item 7 of argv) as integer)")
    if "notes" in fields:
        parts.append("body:(item 9 of argv)")
    if "completed" in fields:
        parts.append('completed:((item 11 of argv) is "true")')
    return (PRELUDE + "\non run argv\n\tset rid to item 1 of argv\n\ttell application \"Reminders\"\n"
            "\t\tset properties of (reminder id rid) to {" + ", ".join(parts) + "}\n"
            "\tend tell\n\treturn \"ok\"\nend run\n")

CREATE_SCRIPT = PRELUDE + """
on run argv
	set listName to item 1 of argv
	tell application "Reminders"
		set lst to first list whose name is listName
		if (item 5 of argv) is "" then
			set r to make new reminder at end of reminders of lst with properties {name:(item 2 of argv), priority:((item 4 of argv) as integer)}
		else
			set r to make new reminder at end of reminders of lst with properties {name:(item 2 of argv), priority:((item 4 of argv) as integer), body:(item 5 of argv)}
		end if
		set newId to id of r
		try
			if (item 3 of argv) is not "" then set properties of (reminder id newId) to {due date:(my parseDate(item 3 of argv))}
		on error errMsg number errNum
			-- Creacion atomica: si algo falla, no se deja una tarea a medias.
			try
				delete (reminder id newId)
			end try
			error errMsg number errNum
		end try
		return newId
	end tell
end run
"""

DELETE_SCRIPT = """
on run argv
	tell application "Reminders"
		delete (reminder id (item 1 of argv))
	end tell
	return "ok"
end run
"""


class Refused(Exception):
    pass


def osa(script, *args):
    r = subprocess.run(
        ["osascript", "-"] + [str(a) for a in args],
        input=script, capture_output=True, text=True, timeout=90,
    )
    if r.returncode != 0:
        raise RuntimeError((r.stderr or "osascript fallo").strip()[:300])
    return r.stdout.rstrip("\n")


def writable_lists():
    try:
        with open(WRITABLE_FILE, encoding="utf-8") as f:
            return {line.strip() for line in f if line.strip()}
    except FileNotFoundError:
        return set()


def require_writable(list_name):
    if list_name not in writable_lists():
        raise Refused("La lista '%s' no esta habilitada para escritura." % list_name)


def get_state(rid):
    try:
        out = osa(GET_SCRIPT, rid)
    except RuntimeError as e:
        if "-1728" in str(e):
            raise Refused("Esa tarea ya no existe en Recordatorios (¿cambió en otro dispositivo?). "
                          "Actualiza la lista.")
        raise
    p = out.split(SEP)
    if len(p) != 6:
        raise RuntimeError("Respuesta inesperada al leer la tarea.")
    return {
        "title": p[0], "due": p[1], "priority": int(p[2]), "notes": p[3],
        "completed": p[4] == "true", "list": p[5],
    }


def public_state(rid, st):
    return {
        "id": rid, "title": st["title"], "due": st["due"],
        "priority": PRIO_NAME.get(st["priority"], "ninguna"),
        "notes": st["notes"], "completed": st["completed"], "list": st["list"],
    }


def apply_fields(rid, fields):
    args = [
        rid,
        "1" if "title" in fields else "0", fields.get("title", ""),
        "1" if "due" in fields else "0", fields.get("due", ""),
        "1" if "priority" in fields else "0", str(fields.get("priority", 0)),
        "1" if "notes" in fields else "0", fields.get("notes", ""),
        "1" if "completed" in fields else "0", "true" if fields.get("completed") else "false",
    ]
    osa(set_script(fields), *args)


def log_entry(entry):
    entry["ts"] = datetime.datetime.now().isoformat()
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry["ts"]


def read_log():
    out = []
    try:
        with open(LOG_FILE, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
    except FileNotFoundError:
        pass
    return out


def check_id(rid):
    if not isinstance(rid, str) or not ID_RE.match(rid):
        raise Refused("Identificador de tarea invalido.")


def check_due(due):
    if not isinstance(due, str):
        raise Refused("La fecha debe ser texto 'AAAA-MM-DD HH:MM'.")
    if due == "":
        return
    if not DUE_RE.match(due):
        raise Refused("Formato de fecha invalido: usa 'AAAA-MM-DD HH:MM'.")
    try:
        datetime.datetime.strptime(due, "%Y-%m-%d %H:%M")
    except ValueError:
        raise Refused("La fecha no existe en el calendario.")


def check_priority(p):
    if p not in PRIO:
        raise Refused("Prioridad invalida: usa alta, media, baja o ninguna.")
    return PRIO[p]


def check_text(value, name, limit):
    if not isinstance(value, str):
        raise Refused("'%s' debe ser texto." % name)
    if len(value) > limit:
        raise Refused("'%s' es demasiado largo (maximo %d)." % (name, limit))


def verify(st, wanted):
    """Compara lo que quedo en Recordatorios con lo pedido. Devuelve lista de diferencias."""
    diffs = []
    for k, v in wanted.items():
        if st.get(k) != v:
            diffs.append("%s: pedido %r, quedo %r" % (k, v, st.get(k)))
    return diffs


def restore(rid, before, keys, current=None):
    """Devuelve a su valor anterior SOLO los campos de 'keys' que difieren.
    Devuelve (ok, nota, estado_final). estado_final es None si hubo un error."""
    note = ""
    fields = {}
    try:
        if current is None:
            current = get_state(rid)
        for k in keys:
            if k == "due" and before["due"] == "":
                # macOS no permite quitar una fecha por script.
                if current["due"] != "":
                    note = "La fecha no se puede quitar por script; quitala a mano en Recordatorios."
                continue
            if current[k] != before[k]:
                fields[k] = before[k]
        if fields:
            apply_fields(rid, fields)
            after = get_state(rid)
        else:
            after = current
        diffs = verify(after, fields)
        return (not diffs and not note), note, after
    except Exception as e:  # noqa: BLE001
        return False, "No pude restaurar: %s" % str(e)[:150], None


def do_create(cmd):
    list_name = cmd.get("list", "")
    require_writable(list_name)
    title = cmd.get("title", "").strip()
    if not title:
        raise Refused("La tarea necesita un titulo.")
    check_text(title, "title", 300)
    due = cmd.get("due", "")
    check_due(due)
    prio = check_priority(cmd.get("priority", "ninguna"))
    notes = cmd.get("notes", "")
    check_text(notes, "notes", 2000)

    rid = osa(CREATE_SCRIPT, list_name, title, due, prio, notes)
    st = get_state(rid)
    diffs = verify(st, {"title": title, "due": due, "priority": prio, "notes": notes, "list": list_name})
    log_entry({"action": "create", "id": rid, "list": list_name, "after": st})
    res = {"ok": not diffs, "action": "create", "state": public_state(rid, st)}
    if diffs:
        res["error"] = "Se creo, pero quedo distinto a lo pedido: " + "; ".join(diffs)
    return res


def do_edit(cmd):
    action = cmd["action"]
    rid = cmd.get("id")
    check_id(rid)
    before = get_state(rid)
    require_writable(before["list"])   # se comprueba ANTES de escribir nada

    fields = {}
    if action == "complete":
        fields["completed"] = True
    elif action == "uncomplete":
        fields["completed"] = False
    else:
        if "title" in cmd:
            check_text(cmd["title"], "title", 300)
            if not cmd["title"].strip():
                raise Refused("El titulo no puede quedar vacio.")
            fields["title"] = cmd["title"].strip()
        if "due" in cmd:
            check_due(cmd["due"])
            if cmd["due"] == "":
                raise Refused("Recordatorios no permite quitar una fecha por script. "
                              "Puedo cambiarla por otra, o quitala tu a mano.")
            fields["due"] = cmd["due"]
        if "priority" in cmd:
            fields["priority"] = check_priority(cmd["priority"])
        if "notes" in cmd:
            check_text(cmd["notes"], "notes", 2000)
            fields["notes"] = cmd["notes"]
        if not fields:
            raise Refused("No se pidio ningun cambio.")

    if all(before.get(k) == v for k, v in fields.items()):
        return {"ok": True, "action": action, "unchanged": True, "state": public_state(rid, before)}

    # Se registra ANTES de escribir, con los valores anteriores: si algo falla a medias,
    # el cambio parcial queda documentado y se puede revertir.
    ts = log_entry({"action": action, "id": rid, "list": before["list"],
                    "before": before, "wanted": fields})
    try:
        apply_fields(rid, fields)
    except Exception as e:  # noqa: BLE001
        ok_rb, note, _ = restore(rid, before, list(fields.keys()))
        log_entry({"action": "failed", "of": ts, "error": str(e)[:200], "rolled_back": ok_rb})
        msg = "No se pudo aplicar el cambio (%s). " % str(e)[:120]
        msg += "La tarea se restauro a como estaba." if ok_rb else ("No se pudo restaurar del todo. " + note)
        try:
            st = public_state(rid, get_state(rid))
        except Exception:  # noqa: BLE001
            st = {}
        return {"ok": False, "action": action, "error": msg, "state": st}
    after = get_state(rid)
    diffs = verify(after, fields)
    log_entry({"action": "result", "of": ts, "after": after})
    res = {"ok": not diffs, "action": action, "state": public_state(rid, after)}
    if diffs:
        res["error"] = "Quedo distinto a lo pedido: " + "; ".join(diffs)
    return res


def pick_undo_target(since=None):
    """Busca el ultimo cambio que se pueda deshacer. Si la tarea de una entrada ya no existe
    (se borro o cambio por otro lado), la marca como saltada y sigue con la anterior, para que
    el deshacer nunca se quede atascado. Devuelve (entrada, estado_actual)."""
    while True:
        entries = read_log()
        undone = {e.get("of") for e in entries if e.get("action") == "undo"}
        undone |= {e.get("of") for e in entries if e.get("action") == "failed" and e.get("rolled_back")}
        target = None
        for e in reversed(entries):
            if (e.get("action") in ("create", "complete", "uncomplete", "update")
                    and e["ts"] not in undone and (since is None or e["ts"] >= since)):
                target = e
                break
        if target is None:
            raise Refused("No hay cambios para deshacer.")
        try:
            return target, get_state(target["id"])
        except Refused as e:
            if "ya no existe" in str(e):
                log_entry({"action": "undo", "of": target["ts"], "id": target["id"],
                           "skipped": "la tarea ya no existe"})
                continue
            raise


def do_undo(since=None):
    """Deshace el ultimo cambio. Con 'since' (marca de tiempo ISO) solo considera cambios
    posteriores: la app lo usa para no deshacer nunca algo de una sesion anterior."""
    target, current = pick_undo_target(since)
    rid = target["id"]
    if target["action"] == "create":
        require_writable(current["list"])
        osa(DELETE_SCRIPT, rid)
        log_entry({"action": "undo", "of": target["ts"], "id": rid, "removed_created": True})
        return {"ok": True, "action": "undo", "undid": "create", "id": rid,
                "removed": target["after"]["title"]}

    require_writable(current["list"])
    b = target["before"]
    ok_rb, note, after = restore(rid, b, ["title", "due", "priority", "notes", "completed"], current)
    if after is None:
        after = get_state(rid)
    log_entry({"action": "undo", "of": target["ts"], "id": rid, "before": current, "after": after})
    res = {"ok": ok_rb or bool(note) and not note.startswith("No pude"), "action": "undo",
           "undid": target["action"], "state": public_state(rid, after)}
    if note:
        res["warning"] = note
    elif not ok_rb:
        res["error"] = "Al deshacer la tarea no quedo igual que antes."
    return res


def main():
    try:
        cmd = json.loads(sys.stdin.read())
        action = cmd.get("action")
        if action == "create":
            res = do_create(cmd)
        elif action in ("complete", "uncomplete", "update"):
            res = do_edit(cmd)
        elif action == "undo":
            res = do_undo(cmd.get("since"))
        else:
            raise Refused("Accion desconocida: %r" % (action,))
    except Refused as e:
        res = {"ok": False, "refused": True, "error": str(e)}
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
    print(json.dumps(res, ensure_ascii=False))
    sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
