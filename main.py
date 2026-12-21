import json
import sys
from pathlib import Path

import numpy as np

from sono_align import analysis, audio, calibration
from sono_align.config import Config
from sono_align.sweep import deconvolve, log_sweep, playback_signal


def ask(prompt: str, default: str) -> str:
    answer = input(f"{prompt} [{default}] : ").strip()
    return answer if answer else default


def ask_int(prompt: str, default: int) -> int:
    return int(ask(prompt, str(default)))


def ask_float(prompt: str, default: float) -> float:
    return float(ask(prompt, str(default)))


def run_measurement(cfg: Config, playback: np.ndarray, sweep: np.ndarray,
                    in_dev, out_dev, out_channel: int, in_channel: int,
                    cal) -> np.ndarray:
    recorded = audio.measure(playback, cfg.sample_rate, in_dev, out_dev, out_channel, in_channel)
    level = audio.peak_dbfs(recorded)
    print(f"Niveau mesuré : {level:.1f} dBFS")
    if level > -1.0:
        print("ATTENTION : niveau très proche de la saturation, baissez le gain d'entrée.")
    if level < -40.0:
        print("ATTENTION : signal très faible, montez le volume ou le gain micro.")
    if cal is not None:
        recorded = calibration.apply_mic_correction(recorded, cfg.sample_rate, cal)
    return deconvolve(recorded, sweep, cfg)


def terminal_main() -> None:
    print("=== Alignement temporel têtes + SUB ===")
    print("Mesure acoustique par sweep, calcul du délai au point de croisement.\n")

    cfg = Config()
    cfg.crossover = ask_float("Fréquence de croisement (Hz)", cfg.crossover)
    cfg.band_low = cfg.crossover * 2.0 / 3.0
    cfg.band_high = cfg.crossover * 4.0 / 3.0
    cfg.sample_rate = ask_int("Fréquence d'échantillonnage", cfg.sample_rate)

    cal = None
    cal_path = ask("Fichier de calibration ECM8000 (vide = sans)", "")
    if cal_path:
        cal = calibration.load_calibration(cal_path)
        print(f"Calibration chargée : {len(cal[0])} points.")

    print("\nPériphériques audio détectés :")
    audio.list_devices()
    in_dev = ask_int("\nNuméro du périphérique d'ENTRÉE (CQ-20B)", 0)
    out_dev = ask_int("Numéro du périphérique de SORTIE (CQ-20B)", in_dev)
    in_channel = ask_int("Canal d'entrée du micro", 1)
    channel_left = ask_int("Sortie audio du Canal A", 1)
    channel_right = ask_int("Sortie audio du Canal B", 2)
    channels = ask("Canaux à mesurer (A, B ou AB)", "AB").upper()

    playback = playback_signal(cfg)
    sweep = log_sweep(cfg)
    report = {"crossover_hz": cfg.crossover, "sample_rate": cfg.sample_rate, "sides": {}}

    channel_sides = {"A": "L", "B": "R", "L": "L", "R": "R"}
    channel_names = {"L": "A", "R": "B"}
    for channel in channels:
        side = channel_sides.get(channel)
        if side is None:
            raise ValueError("Canal inconnu. Utilisez A, B ou AB.")
        display_channel = channel_names[side]
        out_channel = channel_left if side == "L" else channel_right
        print(f"\n### Canal {display_channel} ###")
        print("Placez le micro au point d'écoute, à hauteur d'oreille.")
        input("ÉTEIGNEZ les SUB (seules les têtes doivent jouer), puis appuyez sur Entrée...")
        ir_top = run_measurement(cfg, playback, sweep, in_dev, out_dev, out_channel, in_channel, cal)
        input("ÉTEIGNEZ les têtes et ALLUMEZ les SUB, puis appuyez sur Entrée...")
        ir_sub = run_measurement(cfg, playback, sweep, in_dev, out_dev, out_channel, in_channel, cal)
        result = analysis.estimate_delay(ir_top, ir_sub, cfg)
        print()
        print(analysis.format_result(result, cfg, display_channel))
        report["sides"][side] = result.to_dict()

    report_path = Path("rapport_alignement.json")
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nRapport enregistré : {report_path.resolve()}")
    print("Reportez les délais dans vos DSP, puis relancez le programme :")
    print("le délai restant doit être proche de 0 ms et la phase après correction proche de 0°.")


def main() -> None:
    if "--terminal" in sys.argv[1:]:
        terminal_main()
    else:
        from gui import main as gui_main
        gui_main()


if __name__ == "__main__":
    main()
