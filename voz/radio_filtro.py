"""Efecto de radio: pasa banda 300-3000 Hz, compresión, estática y squelch.

Entrada y salida: float32 mono en [-1, 1].
"""
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

_BANDA = (300.0, 3000.0)
# intensidad -> nivel de la estática en dBFS
_ESTATICA_DB = {"normal": -26.0, "fuerte": -12.0}


def _pasa_banda(x: np.ndarray, sr: int) -> np.ndarray:
    sos = butter(4, _BANDA, btype="bandpass", fs=sr, output="sos")
    return sosfilt(sos, x).astype(np.float32)


def _normalizar(x: np.ndarray, dbfs: float = -1.0) -> np.ndarray:
    pico = float(np.max(np.abs(x))) if x.size else 0.0
    if pico < 1e-9:
        return x
    return (x * (10 ** (dbfs / 20) / pico)).astype(np.float32)


def _ruido_banda(n: int, sr: int, rng: np.random.Generator) -> np.ndarray:
    r = _pasa_banda(rng.standard_normal(n).astype(np.float32), sr)
    return r / (np.max(np.abs(r)) + 1e-9)


def aplicar(x: np.ndarray, sr: int, intensidad: str = "normal", semilla: int = 0) -> np.ndarray:
    if intensidad not in _ESTATICA_DB:
        raise ValueError(f"intensidad inválida: {intensidad!r} (normal | fuerte)")
    rng = np.random.default_rng(semilla)
    x = np.asarray(x, dtype=np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)

    # voz: banda + compresión
    x = _pasa_banda(x, sr)
    x = np.tanh(x * 2.5).astype(np.float32)
    x = _normalizar(x, -1.0)

    # squelch: 120 ms de ruido al inicio y "kssh" de 80 ms al final
    n_ini, n_fin = int(0.120 * sr), int(0.080 * sr)
    ini = _ruido_banda(n_ini, sr, rng) * 0.25
    fin = _ruido_banda(n_fin, sr, rng) * 0.35 * np.linspace(1, 0, n_fin, dtype=np.float32)
    x = np.concatenate([ini, x, fin]).astype(np.float32)

    # cortes de 150 ms en silencio (solo fuerte)
    if intensidad == "fuerte":
        corte = int(0.150 * sr)
        for frac in (0.25, 0.5, 0.75):
            i = int(len(x) * frac)
            x[i : i + corte] = 0.0

    # estática continua
    ruido = _ruido_banda(len(x), sr, rng)
    x = x + ruido * 10 ** (_ESTATICA_DB[intensidad] / 20)
    return _normalizar(x, -1.0)


def a_wav(x: np.ndarray, sr: int, ruta: str) -> None:
    sf.write(ruta, np.asarray(x, dtype=np.float32), sr, subtype="PCM_16")
