import time
from importlib.resources import files

import numpy as np
import openwakeword
import sounddevice as sd

from openwakeword.model import Model


class WakeWordDetector:

    def __init__(self, threshold=0.5, confirmation_frames=3, cooldown_seconds=5):

        self.threshold = threshold
        self.confirmation_frames = confirmation_frames
        self.cooldown_seconds = cooldown_seconds
        self.last_detection_time = 0.0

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

            consecutive_frames = 0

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

                cooldown_complete = (
                    time.monotonic() - self.last_detection_time
                    >= self.cooldown_seconds
                )

                # Display microphone activity and confidence periodically.
                if not hasattr(self, "frame_count"):
                    self.frame_count = 0

                self.frame_count += 1

                if self.frame_count % 10 == 0:
                    volume = np.sqrt(np.mean(audio.astype(np.float32) ** 2))


                # Require a stable detection and suppress repeated triggers
                # immediately after a session ends.
                if not cooldown_complete:
                    consecutive_frames = 0
                elif score >= self.threshold:
                    consecutive_frames += 1
                else:
                    consecutive_frames = 0

                if (
                    cooldown_complete
                    and consecutive_frames >= self.confirmation_frames
                ):
                    self.last_detection_time = time.monotonic()
                    self.model.reset()

                    return True

    def listen_while_alarm(self, stopped_event):
        """Listen and drive an alarm tone from one duplex audio stream."""
        frame_size = 1280
        consecutive_frames = 0
        frame_index = 0
        rate = 16000
        tone_time = np.arange(frame_size, dtype=np.float32) / rate
        tone = (np.sin(2 * np.pi * 880 * tone_time) * 0.16 * 32767).astype(np.int16)
        silence = np.zeros(frame_size, dtype=np.int16)
        self.model.reset()
        with sd.Stream(samplerate=rate, channels=1, dtype="int16", blocksize=frame_size) as stream:
            while not stopped_event.is_set():
                audio, overflowed = stream.read(frame_size)
                score = self.model.predict(np.squeeze(audio))[self.score_key]
                if time.monotonic() - self.last_detection_time < self.cooldown_seconds:
                    consecutive_frames = 0
                elif score >= self.threshold:
                    consecutive_frames += 1
                else:
                    consecutive_frames = 0
                if consecutive_frames >= self.confirmation_frames:
                    self.last_detection_time = time.monotonic()
                    self.model.reset()
                    return True
                # Brief tone followed by a longer quiet interval helps the
                # detector hear the wake phrase clearly.
                in_cycle = frame_index % 20
                stream.write(tone if in_cycle < 6 else silence)
                frame_index += 1
        return False
