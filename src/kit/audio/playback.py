import numpy as np
import sounddevice as sd

class AudioPlayback:

    def __init__(self, sample_rate=24000):
        self.sample_rate = sample_rate
        self.stream = None

    def start(self):
        self.stream = sd.OutputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype='int16'
        )

        self.stream.start()

    def write(self, audio_data: bytes):
        if not audio_data:
            return

        audio_array = np.frombuffer(
            audio_data,
            dtype=np.int16
        )

        self.stream.write(audio_array)

    def stop(self):
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None