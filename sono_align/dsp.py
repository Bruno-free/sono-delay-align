import numpy as np
from scipy import signal


def bandpass(x: np.ndarray, fs: int, low: float, high: float, order: int = 4) -> np.ndarray:
    sos = signal.butter(order, [low, high], btype="bandpass", fs=fs, output="sos")
    return signal.sosfiltfilt(sos, x)


def arrival_time(ir: np.ndarray, fs: int, threshold_db: float = -20.0) -> float:
    """Début du son direct : premier franchissement de seuil sur une enveloppe RMS locale."""
    window = max(1, int(0.002 * fs))
    energy = np.convolve(ir ** 2, np.ones(window) / window, mode="same")
    envelope = np.sqrt(energy)
    peak = envelope.max()
    if peak <= 0:
        raise ValueError("Signal mesuré silencieux : vérifiez le micro et les niveaux.")
    noise_floor = float(np.median(envelope))
    threshold = max(peak * 10.0 ** (threshold_db / 20.0), noise_floor * 4.0)
    if peak < threshold:
        raise ValueError("Son direct noyé dans le bruit : montez le niveau de mesure.")
    above = np.flatnonzero(envelope >= threshold)
    if len(above) == 0:
        raise ValueError("Son direct introuvable dans la mesure.")
    idx = int(above[0])
    if 0 < idx < len(envelope):
        y0, y1 = envelope[idx - 1], envelope[idx]
        if y1 > y0:
            frac = (threshold - y0) / (y1 - y0)
            return (idx - 1 + np.clip(frac, 0.0, 1.0)) / fs
    return idx / fs


def cross_correlation_lag(a: np.ndarray, b: np.ndarray, fs: int, center_s: float, max_dev_s: float) -> tuple[float, float]:
    """Retard tau maximisant r(tau) = somme a(t) * b(t + tau), autour de center_s.

    Retourne (tau en secondes, coefficient de corrélation normalisé).
    """
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    spectrum_a = np.fft.rfft(a, n)
    spectrum_b = np.fft.rfft(b, n)
    corr = np.fft.irfft(np.conj(spectrum_a) * spectrum_b, n)
    lags = np.arange(n)
    lags[lags > n // 2] -= n
    center = center_s * fs
    dev = max_dev_s * fs
    mask = np.abs(lags - center) <= dev
    if not np.any(mask):
        raise ValueError("Fenêtre de corrélation vide.")
    masked = np.where(mask, corr, -np.inf)
    best = int(np.argmax(masked))
    energy = np.sqrt(np.sum(a ** 2) * np.sum(b ** 2))
    quality = float(corr[best] / energy) if energy > 0 else 0.0
    lag_samples = float(lags[best])
    if 0 < best < n - 1 and mask[best - 1] and mask[best + 1]:
        y0, y1, y2 = corr[best - 1], corr[best], corr[best + 1]
        denom = y0 - 2.0 * y1 + y2
        if denom != 0:
            lag_samples += float(np.clip(0.5 * (y0 - y2) / denom, -1.0, 1.0))
    return lag_samples / fs, quality


def complex_amplitude(x: np.ndarray, fs: int, freq: float) -> complex:
    t = np.arange(len(x)) / fs
    return complex(np.sum(x * np.exp(-2j * np.pi * freq * t)))


def phase_difference_deg(a: np.ndarray, b: np.ndarray, fs: int, freq: float) -> float:
    """Phase de b moins phase de a à la fréquence donnée, en degrés dans ]-180, 180]."""
    diff = np.angle(complex_amplitude(b, fs, freq) * np.conj(complex_amplitude(a, fs, freq)))
    return float(np.degrees(diff))
