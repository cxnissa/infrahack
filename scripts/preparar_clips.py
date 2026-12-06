"""audio/crudo/*.m4a (celular) -> audio/clips/*.wav (16 kHz mono + efecto radio).

Uso:
  python scripts/preparar_clips.py              # todos
  python scripts/preparar_clips.py c01 c03      # solo algunos
  python scripts/preparar_clips.py c01=c01final-2 c04=c04final-2   # elegir toma: id=archivo (sin extensión)
  python scripts/preparar_clips.py --sin-estatica   # solo conversión, en audio/clips_limpios/
Usa afconvert (viene con macOS; no hay ffmpeg).
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import soundfile as sf

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from voz import radio_filtro  # noqa: E402

CRUDO = RAIZ / "audio" / "crudo"
CLIPS = RAIZ / "audio" / "clips"
LIMPIOS = RAIZ / "audio" / "clips_limpios"
EXTS = {".m4a", ".mp3", ".wav", ".aac", ".caf", ".mp4"}


def intensidades() -> dict:
    """clip_id -> 'normal'|'fuerte' según guion.json (campo opcional 'estatica')."""
    ruta = RAIZ / "data" / "guion.json"
    if not ruta.exists():
        return {}
    pasos = json.loads(ruta.read_text()).get("pasos", [])
    return {p["clip_id"]: p.get("estatica", "normal") for p in pasos if p.get("clip_id")}


def a_wav_16k(origen: Path, destino: Path) -> None:
    subprocess.run(
        ["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(origen), str(destino)],
        check=True, capture_output=True,
    )


def preparar(origen: Path, intensidad: str, con_efecto: bool = True, clip_id: str | None = None) -> Path:
    clip_id = clip_id or origen.stem
    carpeta = CLIPS if con_efecto else LIMPIOS
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{clip_id}.wav"
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / f"{clip_id}.wav"
        a_wav_16k(origen, base)
        if not con_efecto:
            destino.write_bytes(base.read_bytes())
        else:
            x, sr = sf.read(base, dtype="float32")
            radio_filtro.a_wav(radio_filtro.aplicar(x, sr, intensidad), sr, str(destino))
    return destino


def main(args: list[str]) -> None:
    con_efecto = "--sin-estatica" not in args
    pedidos = [a for a in args if not a.startswith("--")]
    todos = {p.stem: p for p in CRUDO.iterdir() if p.suffix.lower() in EXTS}
    trabajos = []  # (clip_id, archivo)
    for a in pedidos:
        clip_id, _, archivo = a.partition("=")
        if archivo not in ("",) and archivo not in todos:
            print(f"No existe audio/crudo/{archivo}.*")
            return
        trabajos.append((clip_id, todos[archivo or clip_id]) if (archivo or clip_id) in todos else (clip_id, None))
    if not pedidos:
        trabajos = [(k, v) for k, v in sorted(todos.items())]
    trabajos = [(c, f) for c, f in trabajos if f is not None]
    if not trabajos:
        print(f"No hay audios en {CRUDO}")
        return
    niveles = intensidades()
    for clip_id, a in trabajos:
        nivel = niveles.get(clip_id, "normal")
        out = preparar(a, nivel, con_efecto, clip_id)
        print(f"{a.name} -> {out.relative_to(RAIZ)}" + (f" ({nivel})" if con_efecto else " (sin efecto)"))


if __name__ == "__main__":
    main(sys.argv[1:])
