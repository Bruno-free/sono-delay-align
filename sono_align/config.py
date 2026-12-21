from dataclasses import dataclass


@dataclass
class Config:
    sample_rate: int = 48000
    f_start: float = 20.0
    f_stop: float = 16000.0
    sweep_duration: float = 3.0
    sweep_level_db: float = -14.0
    pre_silence: float = 0.5
    post_silence: float = 1.0
    crossover: float = 90.0
    band_low: float = 60.0
    band_high: float = 120.0
    top_band_low: float = 300.0
    top_band_high: float = 5000.0
    top_phase_frequency: float = 1000.0
    speed_of_sound: float = 343.0
