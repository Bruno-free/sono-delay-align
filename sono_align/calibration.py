import re

import numpy as np


def load_calibration(path: str) -> tuple[np.ndarray, np.ndarray]:
    """Lit un fichier de calibration micro (lignes 'fréquence gain_dB')."""
    freqs: list[float] = []
    gains: list[float] = []
    with open(path, encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            line = line.strip()
            if not line or line[0] in "#*;[":
                continue
            parts = re.split(r"[;,\s]+", line)
            try:
                freq = float(parts[0])
                gain = float(parts[1])
            except (ValueError, IndexError):
                continue
            if freq > 0:
                freqs.append(freq)
                gains.append(gain)
    if len(freqs) < 2:
        raise ValueError(f"Fichier de calibration illisible : {path}")
    order = np.argsort(freqs)
    return np.array(freqs)[order], np.array(gains)[order]


def apply_mic_correction(recorded: np.ndarray, fs: int, cal: tuple[np.ndarray, np.ndarray]) -> np.ndarray:
    """Corrige le spectre mesuré par la réponse du micro (hors plage : pas de correction)."""
    cal_freqs, cal_gains = cal
    n = len(recorded)
    freqs = np.fft.rfftfreq(n, 1.0 / fs)
    curve = np.interp(np.log10(np.maximum(freqs, 1.0)), np.log10(cal_freqs), cal_gains)
    curve[freqs < cal_freqs[0]] = 0.0
    curve[freqs > cal_freqs[-1]] = 0.0
    spectrum = np.fft.rfft(recorded) * 10.0 ** (-curve / 20.0)
    return np.fft.irfft(spectrum, n)
