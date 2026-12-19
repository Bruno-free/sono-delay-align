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
