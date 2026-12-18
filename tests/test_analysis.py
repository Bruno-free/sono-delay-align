import numpy as np
import pytest
from scipy import signal

from sono_align import analysis, dsp
from sono_align.config import Config
from sono_align.sweep import deconvolve, log_sweep

FS = 48000


def make_cfg() -> Config:
    return Config(sample_rate=FS, crossover=90.0, band_low=60.0, band_high=120.0)


def delayed_pulse(delay_s: float, low: float, high: float, duration: float = 0.4) -> np.ndarray:
    n = int(duration * FS)
    impulse = np.zeros(n)
    start = int(round(delay_s * FS))
    impulse[start] = 1.0
    sos = signal.butter(4, [low, high], btype="bandpass", fs=FS, output="sos")
    return signal.sosfilt(sos, impulse)


def test_deconvolution_retrouve_impulsion():
    cfg = make_cfg()
    sweep = log_sweep(cfg)
    ir_true = np.zeros(int(0.2 * FS))
    delay_samples = int(0.0123 * FS)
    ir_true[delay_samples] = 1.0
    ir_true[delay_samples + 100] = 0.5
    recorded = signal.fftconvolve(sweep, ir_true)[: len(sweep) + len(ir_true)]
    recorded = np.concatenate([recorded, np.zeros(len(sweep))])
    ir = deconvolve(recorded, sweep, cfg)
    peak = int(np.argmax(np.abs(ir)))
    assert abs(peak - delay_samples) <= 2


@pytest.mark.parametrize("delta_ms", [2.3, -1.1, 5.0, -4.2])
def test_delai_retrouve_sur_signaux_identiques(delta_ms):
    cfg = make_cfg()
    delta_s = delta_ms / 1000.0
    base = 0.05
    ir_top = delayed_pulse(base, 60.0, 120.0)
    ir_sub = delayed_pulse(base + delta_s, 60.0, 120.0)
    result = analysis.estimate_delay(ir_top, ir_sub, cfg)
    assert result.delay_ms == pytest.approx(delta_ms, abs=0.2)
    assert result.path_to_delay == ("têtes" if delta_ms > 0 else "SUB")
    assert abs(result.phase_after_deg) < 10.0
    assert result.quality > 0.9


def test_delai_avec_filtres_reels_et_bruit():
    cfg = make_cfg()
    rng = np.random.default_rng(42)
    delta_s = 0.0023
    n = int(0.4 * FS)
    impulse_top = np.zeros(n)
    impulse_sub = np.zeros(n)
    impulse_top[int(0.05 * FS)] = 1.0
    impulse_sub[int((0.05 + delta_s) * FS)] = 1.0
    ir_top = signal.sosfilt(signal.butter(4, 90.0, "highpass", fs=FS, output="sos"), impulse_top)
    ir_sub = signal.sosfilt(signal.butter(4, 90.0, "lowpass", fs=FS, output="sos"), impulse_sub)
    ir_top += 0.001 * rng.standard_normal(n)
    ir_sub += 0.001 * rng.standard_normal(n)
    result = analysis.estimate_delay(ir_top, ir_sub, cfg)
    assert result.delay_ms == pytest.approx(2.3, abs=0.5)
    assert result.path_to_delay == "têtes"
    assert result.quality > 0.7
    assert abs(result.phase_after_deg) < 30.0


def test_signal_silencieux_leve_erreur():
    cfg = make_cfg()
    with pytest.raises(ValueError):
        dsp.arrival_time(np.zeros(FS), FS)
