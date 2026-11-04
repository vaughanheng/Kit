from importlib.metadata import files

import numpy as np
import openwakeword
import sounddevice as sd
from importlib.resources import files

from openwakeword.model import Model


class WakeWordDetector:

    def __init__(self, threshold=0.5):

        self.threshold = threshold

        model_path = (
                files(openwakeword)
                / "resources"
                / "models"
                / "hey_jarvis_v0.1.onnx"
        )

        # Load the pretrained Hey Jarvis model.
        self.model = Model(
            wakeword_model_paths=[str(model_path)]
        )

        self.score_key = next(iter(self.model.models.keys()))

    def listen(self):

        # openWakeWord processes 1280 samples at 16 kHz (80 ms).
        frame_size = 1280

        with sd.InputStream(
            samplerate=16000,
            channels=1,
            dtype="int16",
            blocksize=frame_size
        ) as microphone:

            while True:

                # Capture one audio frame.
                audio, overflowed = microphone.read(frame_size)

                if overflowed:
                    print("[WAKEWORD] Audio buffer overflow.")

                # Convert audio into the format expected by openWakeWord.
                audio = np.squeeze(audio)

                # Run wake-word detection.
                predictions = self.model.predict(audio)

                # Retrieve the model's confidence score.
                score = predictions[self.score_key]

                # Display microphone activity and confidence periodically.
                if not hasattr(self, "frame_count"):
                    self.frame_count = 0

                self.frame_count += 1

                if self.frame_count % 10 == 0:
                    volume = np.sqrt(np.mean(audio.astype(np.float32) ** 2))


                # Check whether the wake word was detected.
                if score >= self.threshold:
                    self.model.reset()

                    return True
