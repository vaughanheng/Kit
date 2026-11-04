import asyncio
import threading

import sounddevice as sd

class Microphone:

    def __init__(self, sample_rate=16000, channels=1):
        self.sample_rate = sample_rate
        self.channels = channels
        self.muted = threading.Event()

    def mute(self):
        self.muted.set()

    def unmute(self):
        self.muted.clear()

    async def stream_to_queue(self, audio_queue):

        loop = asyncio.get_running_loop()

        def callback(indata, frames, time, status):
            if status:
                print(f"[KIT] Microphone warning: {status}")

            if self.muted.is_set():
                return

            audio_bytes = bytes(indata)

            loop.call_soon_threadsafe(
                audio_queue.put_nowait,
                audio_bytes
            )

        print("[KIT] Microphone active.")

        with sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="int16",
                blocksize=1600,
                callback=callback
        ):
            # Keep the microphone open indefinitely.
            # The task will be cancelled when we want to stop.
            await asyncio.Event().wait()
