import os

import numpy as np
import pytest

from sono_align import audio


class FakeAsioSettings:
    def __init__(self, channel_selectors):
        self.channel_selectors = channel_selectors


class FakeStream:
    active = False


class FakeSoundDevice:
    def __init__(self, hostapi="MME", channels=2):
        self.hostapi = hostapi
        self.channels = channels
        self.stream = FakeStream()
        self.played = []
        self.playrec_kwargs = None
        self.AsioSettings = FakeAsioSettings

    def query_devices(self, device):
        return {
            "max_input_channels": self.channels,
            "max_output_channels": self.channels,
            "hostapi": 0,
        }

    def query_hostapis(self, index):
        return {"name": self.hostapi}

    def playrec(self, data, samplerate, **kwargs):
        self.playrec_kwargs = {"data": data, "samplerate": samplerate, **kwargs}
        output_mapping = kwargs["output_mapping"]
        played = np.zeros((len(data), max(output_mapping)), dtype=data.dtype)
        for column, channel in enumerate(output_mapping):
            played[:, channel - 1] = data[:, column]
        self.played.append(played)
        return np.zeros((len(data), len(kwargs["input_mapping"])), dtype=np.float32)

    def get_stream(self):
        return self.stream

    def wait(self):
        pass

    def stop(self):
        self.stream.active = False

    def sleep(self, milliseconds):
        pass


def test_measure_envoie_le_sweep_sur_plusieurs_canaux(monkeypatch):
    fake = FakeSoundDevice()
    monkeypatch.setattr(audio, "_sd", lambda: fake)
    playback = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    audio.measure(playback, 10, 0, 0, (1, 2), 1)
    played = fake.played[0][: len(playback)]
    expected = np.column_stack([playback, playback])
    np.testing.assert_array_equal(played, expected)
    assert fake.playrec_kwargs["input_mapping"] == [1]


def test_measure_asio_utilise_playrec_et_des_canaux_contigus(monkeypatch):
    fake = FakeSoundDevice(hostapi="ASIO", channels=24)
    monkeypatch.setattr(audio, "_sd", lambda: fake)
    playback = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    audio.measure(playback, 10, 0, 0, (21, 22), 8)
    kwargs = fake.playrec_kwargs
    assert kwargs["input_mapping"] == [8]
    assert kwargs["output_mapping"] == [21, 22]
    input_settings, output_settings = kwargs["extra_settings"]
    assert input_settings.channel_selectors == list(range(8))
    assert output_settings.channel_selectors == list(range(22))
    played = fake.played[0][: len(playback)]
    np.testing.assert_array_equal(played[:, 20], playback)
    np.testing.assert_array_equal(played[:, 21], playback)
    assert np.count_nonzero(played[:, :20]) == 0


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
