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
    asio = all(
        sd.query_hostapis(info["hostapi"])["name"].lower() == "asio"
        for info in (in_info, out_info)
    )
    if asio:
        stream_inputs = 1
        stream_outputs = len(channels)
        play = np.zeros((len(playback), stream_outputs), dtype=np.float32)
        play[:] = playback[:, None]
        recorded = np.zeros((total, 1), dtype=np.float32)
        captured_channel = 1
        extra_settings = (
            sd.AsioSettings(channel_selectors=[input_channel - 1]),
            sd.AsioSettings(channel_selectors=[channel - 1 for channel in channels]),
        )
    else:
        stream_inputs = n_in
        stream_outputs = n_out
        play = np.zeros((len(playback), n_out), dtype=np.float32)
        for channel in channels:
            play[:, channel - 1] = playback
        recorded = np.zeros((total, n_in), dtype=np.float32)
        captured_channel = input_channel
        extra_settings = None
    state = {"pos": 0}

    def callback(outdata, indata, frames, time_info, status):
        pos = state["pos"]
        outdata.fill(0)
        n = min(frames, len(play) - pos)
        if n > 0:
            outdata[:n] = play[pos:pos + n]
        end = min(pos + frames, total)
        if end > pos:
            recorded[pos:end] = indata[:end - pos]
        state["pos"] = pos + frames

    deadline = time.monotonic() + 3.0 * total / fs + 10.0
    with sd.Stream(device=(input_device, output_device), samplerate=fs,
                   channels=(stream_inputs, stream_outputs), dtype="float32",
                   blocksize=2048, callback=callback, extra_settings=extra_settings):
        while state["pos"] < total:
            if time.monotonic() > deadline:
                raise RuntimeError("Capture audio interrompue (délai dépassé).")
            sd.sleep(50)
    return recorded[:, captured_channel - 1].astype(np.float64)


def peak_dbfs(signal: np.ndarray) -> float:
    peak = float(np.max(np.abs(signal)))
    if peak <= 0:
        return -120.0
    return 20.0 * np.log10(peak)
