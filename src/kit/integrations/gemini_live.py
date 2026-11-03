import os
import asyncio

from dotenv import load_dotenv
from google import genai
from google.genai import types

from kit.audio.playback import AudioPlayback
from kit.audio.microphone import Microphone
from kit.core.states import State

load_dotenv()

class GeminiLive:

    def __init__(self, state_manager):
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing from .env")

        self.client = genai.Client(api_key=api_key)

        # Gemini Live model
        self.model = "gemini-3.8-live"

        self.state_manager = state_manager

    async def run(self):

        print("[SYSTEM] Connecting to Gemini Live...")

        microphone = Microphone()
        playback = AudioPlayback()

        microphone_task = None
        send_task = None

        try:
            async with self.client.aio.live.connect(
                    model=self.model,
                    config=types.LiveConnectConfig(
                        response_modalities=[types.Modality.AUDIO],
                        output_audio_transcription=types.AudioTranscriptionConfig(),
                        system_instruction=(
                                "You are KIT, a helpful personal AI assistant. "
                                "Your responses should be conversational and concise. "
                                "Remember the context of our conversation."
                        ),
                    ),
            ) as session:

                print("[SYSTEM] Connected successfully!")
                print("[SYSTEM] Press CTRL+C to stop.\n")

                # Create one queue for all microphone audio
                audio_queue = asyncio.Queue()

                # Send microphone audio continuously
                async def send_audio():

                    while True:
                        chunk = await audio_queue.get()

                        await session.send_realtime_input(
                            audio=types.Blob(
                                data=chunk,
                                mime_type="audio/pcm;rate=16000"
                            )
                        )

                # Start the microphone once
                microphone_task = asyncio.create_task(
                    microphone.stream_to_queue(audio_queue)
                )

                # Start the audio sender once
                send_task = asyncio.create_task(send_audio())

                audio_chunks = []
                transcription_started = False

                self.state_manager.set_state(State.LISTENING)

                print("[SYSTEM] Listening...")

                while True:
                    # Continuously receive responses from Gemini
                    async for response in session.receive():

                        content = response.server_content

                        if content is None:
                            continue

                        # Collect generated audio
                        if content.model_turn:

                            self.state_manager.set_state(State.THINKING)

                            for part in content.model_turn.parts:

                                if part.inline_data:
                                    audio_chunks.append(
                                        part.inline_data.data
                                    )

                        # Display transcription
                        if content.output_transcription:

                            if not transcription_started:
                                print("[KIT]: ", end="", flush=True)
                                transcription_started = True

                            print(
                                content.output_transcription.text,
                                end="",
                                flush=True
                            )

                        # Gemini has completed its response
                        if content.turn_complete:

                            print("\n")

                            if audio_chunks:
                                self.state_manager.set_state(State.SPEAKING)

                                print("[SYSTEM] Speaking...")

                                playback.play(b"".join(audio_chunks))

                            # Prepare for the next response
                            audio_chunks = []
                            transcription_started = False

                            self.state_manager.set_state(State.LISTENING)

                            print("[SYSTEM] Listening...")

                    print("[DEBUG] Gemini receive loop has ended.")

        except KeyboardInterrupt:
            print("\n[SYSTEM] Shutting down...")

        finally:

            # Stop background tasks
            for task in (microphone_task, send_task):

                if task is not None:
                    task.cancel()

            # Wait for both tasks to finish
            await asyncio.gather(
                *(task for task in (microphone_task, send_task) if task is not None),
                return_exceptions=True
            )

            self.state_manager.set_state(State.RESTING)

            await self.client.aio.aclose()
