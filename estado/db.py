"""SQLite de eventos. Tabla única: eventos(id, n, t, json). El estado NO se guarda (ver motor.py)."""
import json
import sqlite3
import threading

from . import config

DB_PATH = config.DB_PATH  # los tests lo reemplazan con monkeypatch

_lock = threading.RLock()
_con: sqlite3.Connection | None = None
_con_ruta = None


def _conexion() -> sqlite3.Connection:
    """Una conexión por ruta; si DB_PATH cambia (tests) abre otra."""
    global _con, _con_ruta
    if _con is None or _con_ruta != DB_PATH:
        if _con is not None:
            _con.close()
        _con = sqlite3.connect(DB_PATH, check_same_thread=False)
        _con.execute(
            "CREATE TABLE IF NOT EXISTS eventos (id TEXT PRIMARY KEY, n INTEGER NOT NULL, t TEXT, json TEXT NOT NULL)"
        )
        _con.commit()
        _con_ruta = DB_PATH
    return _con


def cerrar() -> None:
    global _con, _con_ruta
    with _lock:
        if _con is not None:
            _con.close()
        _con, _con_ruta = None, None


def guardar(ev: dict) -> dict:
    """Guarda un evento nuevo: le pone id (ev_0001…) y devuelve la copia guardada."""
    with _lock:
        con = _conexion()
        n = (con.execute("SELECT MAX(n) FROM eventos").fetchone()[0] or 0) + 1
        ev = {**ev, "id": f"ev_{n:04d}"}
        con.execute(
            "INSERT INTO eventos (id, n, t, json) VALUES (?, ?, ?, ?)",
            (ev["id"], n, ev.get("t"), json.dumps(ev, ensure_ascii=False)),
        )
        con.commit()
        return ev


def listar() -> list[dict]:
    """Todos los eventos, en el orden en que se guardaron."""
    with _lock:
        filas = _conexion().execute("SELECT json FROM eventos ORDER BY n").fetchall()
    return [json.loads(f[0]) for f in filas]


def obtener(ev_id: str) -> dict | None:
    with _lock:
        fila = _conexion().execute("SELECT json FROM eventos WHERE id = ?", (ev_id,)).fetchone()
    return json.loads(fila[0]) if fila else None


def actualizar(ev_id: str, ev: dict) -> dict:
    """Reemplaza el contenido de un evento (el id no cambia). KeyError si no existe."""
    with _lock:
        con = _conexion()
        ev = {**ev, "id": ev_id}
        cur = con.execute(
            "UPDATE eventos SET t = ?, json = ? WHERE id = ?",
            (ev.get("t"), json.dumps(ev, ensure_ascii=False), ev_id),
        )
        con.commit()
        if cur.rowcount == 0:
            raise KeyError(ev_id)
        return ev


def borrar_todo() -> None:
    with _lock:
        con = _conexion()
        con.execute("DELETE FROM eventos")
        con.commit()
