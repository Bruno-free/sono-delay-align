import os
import sys
import time

import numpy as np


def _enable_asio() -> None:
    if sys.platform == "win32":
        os.environ.setdefault("SD_ENABLE_ASIO", "1")


_enable_asio()


def device_sort_key(device: dict, channel_key: str) -> tuple[int, bool]:
    return device[channel_key], device["hostapi"].lower() == "asio"


def is_cq_device(device: dict) -> bool:
    name = device["name"].lower().replace("-", "").replace(" ", "")
    return "cq20b" in name or "cqasio" in name


def _sd():
    try:
        import sounddevice as sd
    except ImportError as exc:
        raise RuntimeError(
            "Le module 'sounddevice' est requis : pip install -r requirements.txt"
        ) from exc
    return sd


def get_devices() -> list[dict]:
    sd = _sd()
    devices = []
    for index, device in enumerate(sd.query_devices()):
        hostapi = sd.query_hostapis(device["hostapi"])["name"]
        devices.append({
            "index": index,
            "name": device["name"],
            "hostapi": hostapi,
            "max_input_channels": int(device["max_input_channels"]),
            "max_output_channels": int(device["max_output_channels"]),
        })
    return devices


def list_devices() -> None:
    for device in get_devices():
        print(
            f"[{device['index']}] {device['name']} — {device['hostapi']} "
            f"(entrées : {device['max_input_channels']}, sorties : {device['max_output_channels']})"
        )


def measure(playback: np.ndarray, fs: int, input_device, output_device,
            output_channel: int | tuple[int, ...], input_channel: int = 1) -> np.ndarray:
    """Joue le signal sur un ou plusieurs canaux et enregistre le micro en duplex."""
    sd = _sd()
    out_info = sd.query_devices(output_device)
    in_info = sd.query_devices(input_device)
    n_out = int(out_info["max_output_channels"])
    n_in = int(in_info["max_input_channels"])
    channels = (output_channel,) if isinstance(output_channel, int) else tuple(output_channel)
    if not channels or len(set(channels)) != len(channels):
        raise ValueError("La liste des canaux de sortie est vide ou contient des doublons.")
    for channel in channels:
        if not 1 <= channel <= n_out:
            raise ValueError(f"Canal de sortie {channel} inexistant (max {n_out}).")
    if not 1 <= input_channel <= n_in:
        raise ValueError(f"Canal d'entrée {input_channel} inexistant (max {n_in}).")
    total = len(playback) + int(0.2 * fs)
    play = np.zeros((total, len(channels)), dtype=np.float32)
    play[:len(playback)] = playback[:, None]
    asio = all(
        sd.query_hostapis(info["hostapi"])["name"].lower() == "asio"
        for info in (in_info, out_info)
    )
    extra_settings = None
    if asio:
        extra_settings = (
            sd.AsioSettings(channel_selectors=list(range(input_channel))),
            sd.AsioSettings(channel_selectors=list(range(max(channels)))),
        )
    recorded = sd.playrec(
        play, fs, device=(input_device, output_device),
        input_mapping=[input_channel], output_mapping=list(channels),
        dtype="float32", blocksize=2048, extra_settings=extra_settings,
        blocking=False,
    )
    stream = sd.get_stream()
    deadline = time.monotonic() + 3.0 * total / fs + 10.0
    while stream.active:
        if time.monotonic() > deadline:
            sd.stop()
            sd.wait()
            raise RuntimeError("Capture audio interrompue (délai dépassé).")
        sd.sleep(50)
    sd.wait()
    return recorded[:, 0].astype(np.float64)


def peak_dbfs(signal: np.ndarray) -> float:
    peak = float(np.max(np.abs(signal)))
    if peak <= 0:
        return -120.0
    return 20.0 * np.log10(peak)
