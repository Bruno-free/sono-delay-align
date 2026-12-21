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


@dataclass
class SpeakerDelay:
    name: str
    arrival_ms: float
    delay_ms: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class MultiSpeakerResult:
    reference: str
    target_arrival_ms: float
    speakers: list[SpeakerDelay]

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


def _estimate_between(
    ir_a: np.ndarray, ir_b: np.ndarray, cfg: Config,
    label_a: str, label_b: str, band_low: float, band_high: float,
    phase_frequency: float, max_deviation_s: float,
) -> DelayResult:
    fs = cfg.sample_rate
    t_a = dsp.arrival_time(ir_a, fs)
    t_b = dsp.arrival_time(ir_b, fs)
    coarse = t_b - t_a
    band_a = _window_around(dsp.bandpass(ir_a, fs, band_low, band_high), t_a, fs)
    band_b = _window_around(dsp.bandpass(ir_b, fs, band_low, band_high), t_b, fs)
    tau, quality = dsp.cross_correlation_lag(band_a, band_b, fs, coarse, max_deviation_s)
    phase_before = dsp.phase_difference_deg(band_a, band_b, fs, phase_frequency)
    phase_after = _wrap_degrees(phase_before + 360.0 * phase_frequency * tau)
    path = label_a if tau > 0 else label_b
    return DelayResult(
        arrival_top_ms=t_a * 1000.0,
        arrival_sub_ms=t_b * 1000.0,
        delay_ms=tau * 1000.0,
        path_to_delay=path,
        quality=quality,
        phase_before_deg=phase_before,
        phase_after_deg=phase_after,
    )


def estimate_delay(ir_top: np.ndarray, ir_sub: np.ndarray, cfg: Config) -> DelayResult:
    """Détermine quel voie retarder et de combien pour aligner les phases au croisement.

    delay_ms > 0 : les SUB arrivent après les têtes, il faut retarder les têtes.
    delay_ms < 0 : les têtes arrivent après les SUB, il faut retarder les SUB.
    """
    return _estimate_between(
        ir_top, ir_sub, cfg, "têtes", "SUB",
        cfg.band_low, cfg.band_high, cfg.crossover, 0.5 / cfg.crossover,
    )


def compare_tops(ir_left: np.ndarray, ir_right: np.ndarray, cfg: Config) -> DelayResult:
    """Compare les têtes des canaux A et B et désigne celle à retarder."""
    return _estimate_between(
        ir_left, ir_right, cfg, "tête Canal A", "tête Canal B",
        cfg.top_band_low, cfg.top_band_high, cfg.top_phase_frequency, 0.020,
    )


def align_speakers(measurements: dict[str, np.ndarray], cfg: Config) -> MultiSpeakerResult:
    """Calcule des délais positifs en prenant la dernière arrivée comme référence."""
    if len(measurements) < 2:
        raise ValueError("Au moins deux enceintes doivent être mesurées.")
    arrivals = {
        name: dsp.arrival_time(ir, cfg.sample_rate)
        for name, ir in measurements.items()
    }
    reference = max(arrivals, key=arrivals.get)
    target = max(arrivals.values())
    speakers = [
        SpeakerDelay(
            name=name,
            arrival_ms=arrivals[name] * 1000.0,
            delay_ms=max(0.0, target - arrivals[name]) * 1000.0,
        )
        for name in measurements
    ]
    return MultiSpeakerResult(
        reference=reference,
        target_arrival_ms=target * 1000.0,
        speakers=speakers,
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
    channel = {"L": "A", "R": "B"}.get(side, side)
    lines = [f"--- Canal {channel} ---"]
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
