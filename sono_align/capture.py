from . import audio, calibration
from .sweep import deconvolve, log_sweep, playback_signal


def capture_ir(job: dict):
    cfg = job["cfg"]
    cal = None
    if job["calibration_path"]:
        cal = calibration.load_calibration(job["calibration_path"])
    playback = playback_signal(cfg)
    sweep = log_sweep(cfg)
    recorded = audio.measure(
        playback, cfg.sample_rate, job["input_device"], job["output_device"],
        job["output_channel"], job["input_channel"],
    )
    level = audio.peak_dbfs(recorded)
    if cal is not None:
        recorded = calibration.apply_mic_correction(recorded, cfg.sample_rate, cal)
    ir = deconvolve(recorded, sweep, cfg)
    return ir, level
