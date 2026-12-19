from dataclasses import dataclass, asdict

import numpy as np

from .config import Config
from . import dsp


@dataclass
class DelayResult:
    arrival_top_ms: float
    arrival_sub_ms: float
    delay_ms: float
    path_to_delay: str
    quality: float
    phase_before_deg: float
    phase_after_deg: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PolarityResult:
    normal_level_db: float
    invert_level_db: float
    difference_db: float
    recommended_polarity: str
    confident: bool

    def to_dict(self) -> dict:
        return asdict(self)


def _wrap_degrees(value: float) -> float:
    return (value + 180.0) % 360.0 - 180.0


def _window_around(ir: np.ndarray, arrival_s: float, fs: int,
                   pre_s: float = 0.005, post_s: float = 0.2) -> np.ndarray:
    start = max(0, int((arrival_s - pre_s) * fs))
    end = min(len(ir), int((arrival_s + post_s) * fs))
    mask = np.zeros(len(ir))
    mask[start:end] = 1.0
    return ir * mask


def estimate_delay(ir_top: np.ndarray, ir_sub: np.ndarray, cfg: Config) -> DelayResult:
    """Détermine quel voie retarder et de combien pour aligner les phases au croisement.

    delay_ms > 0 : les SUB arrivent après les têtes, il faut retarder les têtes.
    delay_ms < 0 : les têtes arrivent après les SUB, il faut retarder les SUB.
    """
    fs = cfg.sample_rate
    t_top = dsp.arrival_time(ir_top, fs)
    t_sub = dsp.arrival_time(ir_sub, fs)
    coarse = t_sub - t_top
    band_top = _window_around(dsp.bandpass(ir_top, fs, cfg.band_low, cfg.band_high), t_top, fs)
    band_sub = _window_around(dsp.bandpass(ir_sub, fs, cfg.band_low, cfg.band_high), t_sub, fs)
    tau, quality = dsp.cross_correlation_lag(band_top, band_sub, fs, coarse, 0.5 / cfg.crossover)
    phase_before = dsp.phase_difference_deg(band_top, band_sub, fs, cfg.crossover)
    phase_after = _wrap_degrees(phase_before + 360.0 * cfg.crossover * tau)
    path = "têtes" if tau > 0 else "SUB"
    return DelayResult(
        arrival_top_ms=t_top * 1000.0,
        arrival_sub_ms=t_sub * 1000.0,
        delay_ms=tau * 1000.0,
        path_to_delay=path,
        quality=quality,
        phase_before_deg=phase_before,
        phase_after_deg=phase_after,
    )


def _relative_band_level_db(ir: np.ndarray, cfg: Config) -> float:
    fs = cfg.sample_rate
    band = dsp.bandpass(ir, fs, cfg.band_low, cfg.band_high)
    window = max(1, int(0.002 * fs))
    envelope = np.sqrt(np.convolve(band ** 2, np.ones(window) / window, mode="same"))
    peak = int(np.argmax(envelope))
    start = max(0, peak - int(0.010 * fs))
    end = min(len(band), peak + int(0.250 * fs))
    segment = band[start:end]
    rms = float(np.sqrt(np.mean(segment ** 2)))
    return 20.0 * np.log10(max(rms, 1e-12))


def compare_polarity(ir_normal: np.ndarray, ir_invert: np.ndarray, cfg: Config) -> PolarityResult:
    """Compare deux mesures combinées pour détecter une annulation de polarité."""
    normal_level = _relative_band_level_db(ir_normal, cfg)
    invert_level = _relative_band_level_db(ir_invert, cfg)
    difference = abs(normal_level - invert_level)
    recommendation = "normal" if normal_level >= invert_level else "invert"
    return PolarityResult(
        normal_level_db=normal_level,
        invert_level_db=invert_level,
        difference_db=difference,
        recommended_polarity=recommendation,
        confident=difference >= 1.0,
    )


def format_result(res: DelayResult, cfg: Config, side: str) -> str:
    delay_abs_ms = abs(res.delay_ms)
    distance_cm = delay_abs_ms / 1000.0 * cfg.speed_of_sound * 100.0
    samples_48 = delay_abs_ms / 1000.0 * 48000
    samples_96 = delay_abs_ms / 1000.0 * 96000
    lines = [f"--- Côté {side} ---"]
    lines.append(f"Son direct : têtes à {res.arrival_top_ms:.2f} ms | SUB à {res.arrival_sub_ms:.2f} ms")
    if delay_abs_ms < 0.1:
        lines.append("Écart inférieur à 0,1 ms : les deux voies sont déjà alignées.")
    else:
        if res.delay_ms > 0:
            lines.append(f"Les SUB arrivent {delay_abs_ms:.2f} ms après les têtes.")
        else:
            lines.append(f"Les têtes arrivent {delay_abs_ms:.2f} ms après les SUB.")
        lines.append(f"=> Retarder les {res.path_to_delay.upper()} de {delay_abs_ms:.2f} ms")
        lines.append(
            f"   équivalents : {distance_cm:.0f} cm | {samples_48:.0f} échantillons à 48 kHz "
            f"| {samples_96:.0f} échantillons à 96 kHz"
        )
    lines.append(f"Phase à {cfg.crossover:.0f} Hz : avant {res.phase_before_deg:.0f}° | après correction {res.phase_after_deg:.0f}°")
    lines.append(f"Qualité de la corrélation : {res.quality * 100:.0f} %")
    if res.quality < 0.5:
        lines.append("ATTENTION : corrélation faible, refaites la mesure (niveau, bruit, placement du micro).")
    return "\n".join(lines)
