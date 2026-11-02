import numpy as np
import sounddevice as sd


class AudioPlayback:

    def __init__(self, sample_rate=24000):
        self.sample_rate = sample_rate

    def play(self, audio_data: bytes):

        if not audio_data:
            print("[KIT] No audio received.")
            return

        # Convert raw PCM bytes into 16-bit audio samples
        audio_array = np.frombuffer(
            audio_data,
            dtype=np.int16
        )

        # Play through the Mac's default output device
        sd.play(
            audio_array,
            samplerate=self.sample_rate
        )

        sd.wait()
