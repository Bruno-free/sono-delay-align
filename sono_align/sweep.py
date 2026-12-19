import numpy as np

from .config import Config


def log_sweep(cfg: Config) -> np.ndarray:
    """Balayage logarithmique de f_start à f_stop, avec fondus de 10 ms."""
    fs = cfg.sample_rate
    n = int(round(cfg.sweep_duration * fs))
    t = np.arange(n) / fs
    k = np.log(cfg.f_stop / cfg.f_start)
    phase = 2.0 * np.pi * cfg.f_start * cfg.sweep_duration / k * (np.exp(t * k / cfg.sweep_duration) - 1.0)
    x = np.sin(phase)
    fade = max(1, int(0.010 * fs))
    envelope = np.ones(n)
    envelope[:fade] = np.linspace(0.0, 1.0, fade)
    envelope[-fade:] = np.linspace(1.0, 0.0, fade)
    gain = 10.0 ** (cfg.sweep_level_db / 20.0)
    return x * envelope * gain


def playback_signal(cfg: Config) -> np.ndarray:
    """Sweep entouré de silences pour laisser arriver la réponse acoustique."""
    fs = cfg.sample_rate
    pre = np.zeros(int(round(cfg.pre_silence * fs)))
    post = np.zeros(int(round(cfg.post_silence * fs)))
    return np.concatenate([pre, log_sweep(cfg), post])


def deconvolve(recorded: np.ndarray, sweep: np.ndarray, cfg: Config) -> np.ndarray:
    """Réponse impulsionnelle par déconvolution régularisée dans le domaine fréquentiel."""
    n = len(recorded)
    spectrum_x = np.fft.rfft(sweep, n)
    spectrum_y = np.fft.rfft(recorded)
    power = np.abs(spectrum_x) ** 2
    floor = power.max() * 1e-6
    inverse = np.conj(spectrum_x) / np.maximum(power, floor)
    freqs = np.fft.rfftfreq(n, 1.0 / cfg.sample_rate)
    in_band = (freqs >= cfg.f_start / 2.0) & (freqs <= min(cfg.f_stop * 1.5, cfg.sample_rate / 2.0))
    inverse[~in_band] = 0.0
    return np.fft.irfft(spectrum_y * inverse, n)
