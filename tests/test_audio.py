import os

import numpy as np
import pytest

from sono_align import audio


class FakeStream:
    def __init__(self, owner, kwargs):
        self.owner = owner
        self.kwargs = kwargs

    def __enter__(self):
        self.owner.stream = self
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.owner.stream = None


class FakeSoundDevice:
    def __init__(self):
        self.stream = None
        self.played = []

    def query_devices(self, device):
        return {"max_input_channels": 2, "max_output_channels": 2}

    def Stream(self, **kwargs):
        return FakeStream(self, kwargs)

    def sleep(self, milliseconds):
        frames = self.stream.kwargs["blocksize"]
        outdata = np.zeros((frames, 2), dtype=np.float32)
        indata = np.zeros((frames, 2), dtype=np.float32)
        self.stream.kwargs["callback"](outdata, indata, frames, None, None)
        self.played.append(outdata.copy())


def test_measure_envoie_le_sweep_sur_plusieurs_canaux(monkeypatch):
    fake = FakeSoundDevice()
    monkeypatch.setattr(audio, "_sd", lambda: fake)
    playback = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    audio.measure(playback, 10, 0, 0, (1, 2), 1)
    played = np.concatenate(fake.played)[: len(playback)]
    expected = np.column_stack([playback, playback])
    np.testing.assert_array_equal(played, expected)


def test_measure_refuse_les_canaux_en_double(monkeypatch):
    fake = FakeSoundDevice()
    monkeypatch.setattr(audio, "_sd", lambda: fake)
    with pytest.raises(ValueError, match="doublons"):
        audio.measure(np.zeros(4), 10, 0, 0, (1, 1), 1)


def test_get_devices_ajoute_le_pilote_et_le_nombre_de_canaux(monkeypatch):
    class FakeDeviceList:
        def query_devices(self):
            return [{
                "name": "Interface audionumérique (CQ20B)",
                "hostapi": 1,
                "max_input_channels": 24,
                "max_output_channels": 24,
            }]

        def query_hostapis(self, index):
            return {"name": "Windows WASAPI"} if index == 1 else {"name": "MME"}

    monkeypatch.setattr(audio, "_sd", lambda: FakeDeviceList())
    assert audio.get_devices() == [{
        "index": 0,
        "name": "Interface audionumérique (CQ20B)",
        "hostapi": "Windows WASAPI",
        "max_input_channels": 24,
        "max_output_channels": 24,
    }]


def test_enable_asio_active_la_variable_sous_windows(monkeypatch):
    monkeypatch.setattr(audio.sys, "platform", "win32")
    monkeypatch.delenv("SD_ENABLE_ASIO", raising=False)
    audio._enable_asio()
    assert os.environ["SD_ENABLE_ASIO"] == "1"


def test_device_sort_key_privilegie_asio_a_canaux_egaux():
    mme = {"hostapi": "MME", "max_output_channels": 24}
    asio = {"hostapi": "ASIO", "max_output_channels": 24}
    asio_stereo = {"hostapi": "ASIO", "max_output_channels": 2}

    def key(device):
        return audio.device_sort_key(device, "max_output_channels")

    assert max([mme, asio], key=key) is asio
    assert max([mme, asio_stereo], key=key) is mme


def test_is_cq_device_reconnait_le_pilote_asio():
    assert audio.is_cq_device({"name": "CQ ASIO Driver"})
    assert audio.is_cq_device({"name": "Interface audionumérique (CQ20B)"})
    assert not audio.is_cq_device({"name": "Realtek ASIO"})
