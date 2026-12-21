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


def test_sweep_est_attenue_pour_eviter_la_saturation_numerique():
    cfg = make_cfg()
    assert cfg.sweep_level_db == -14.0
    sweep = log_sweep(cfg)
    expected_peak = 10.0 ** (cfg.sweep_level_db / 20.0)
    peak = float(np.max(np.abs(sweep)))
    assert peak <= expected_peak + 1e-6
    assert peak > 0.9 * expected_peak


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


@pytest.mark.parametrize(
    "delta_ms,expected_path",
    [(5.83, "tête Canal A"), (-5.83, "tête Canal B")],
)
def test_comparaison_tetes_designe_celle_a_retarder(delta_ms, expected_path):
    cfg = make_cfg()
    base = 0.05
    ir_left = delayed_pulse(base, cfg.top_band_low, cfg.top_band_high)
    ir_right = delayed_pulse(base + delta_ms / 1000.0, cfg.top_band_low, cfg.top_band_high)
    result = analysis.compare_tops(ir_left, ir_right, cfg)
    assert result.delay_ms == pytest.approx(delta_ms, abs=0.2)
    assert result.path_to_delay == expected_path
    assert result.quality > 0.9


def test_alignement_multi_enceintes_calcule_tous_les_delais():
    cfg = make_cfg()
    measurements = {
        "Tête Canal A": delayed_pulse(0.05000, cfg.top_band_low, cfg.top_band_high),
        "Tête Canal B": delayed_pulse(0.05583, cfg.top_band_low, cfg.top_band_high),
        "SUB Canal A": delayed_pulse(0.05200, cfg.top_band_low, cfg.top_band_high),
        "SUB Canal B": delayed_pulse(0.05400, cfg.top_band_low, cfg.top_band_high),
    }
    result = analysis.align_speakers(measurements, cfg)
    delays = {speaker.name: speaker.delay_ms for speaker in result.speakers}
    assert result.reference == "Tête Canal B"
    assert delays["Tête Canal A"] == pytest.approx(5.83, abs=0.2)
    assert delays["Tête Canal B"] == pytest.approx(0.0, abs=0.001)
    assert delays["SUB Canal A"] == pytest.approx(3.83, abs=0.2)
    assert delays["SUB Canal B"] == pytest.approx(1.83, abs=0.2)
    assert [speaker.name for speaker in result.speakers] == list(measurements)
    assert all(speaker.delay_ms >= 0.0 for speaker in result.speakers)


def test_alignement_multi_enceintes_exige_plusieurs_mesures():
    cfg = make_cfg()
    with pytest.raises(ValueError, match="Au moins deux"):
        analysis.align_speakers({"Tête Canal A": np.zeros(FS)}, cfg)


def test_alignement_multi_enceintes_deja_alignes():
    cfg = make_cfg()
    ir = delayed_pulse(0.05, cfg.top_band_low, cfg.top_band_high)
    result = analysis.align_speakers({"Tête Canal A": ir, "Tête Canal B": ir.copy()}, cfg)
    assert all(speaker.delay_ms == pytest.approx(0.0, abs=0.001) for speaker in result.speakers)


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


def test_comparaison_polarite_detecte_annulation():
    cfg = make_cfg()
    top = delayed_pulse(0.05, 60.0, 120.0)
    sub = 0.8 * delayed_pulse(0.05, 60.0, 120.0)
    constructive = top + sub
    destructive = top - sub
    normal = analysis.compare_polarity(constructive, destructive, cfg)
    assert normal.recommended_polarity == "normal"
    assert normal.confident
    assert normal.difference_db > 3.0
    inverted = analysis.compare_polarity(destructive, constructive, cfg)
    assert inverted.recommended_polarity == "invert"
    assert inverted.confident


def test_comparaison_polarite_ecart_non_concluant():
    cfg = make_cfg()
    ir = delayed_pulse(0.05, 60.0, 120.0)
    result = analysis.compare_polarity(ir, ir.copy(), cfg)
    assert not result.confident
    assert result.difference_db == pytest.approx(0.0)
