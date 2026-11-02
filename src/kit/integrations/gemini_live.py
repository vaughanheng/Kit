import os
import asyncio

from dotenv import load_dotenv
from google import genai
from google.genai import types

from kit.audio.playback import AudioPlayback
from kit.audio.microphone import Microphone
from kit.core.state_manager import StateManager
from kit.core.states import State

load_dotenv()

class GeminiLive:

    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing from .env")

        self.client = genai.Client(api_key=api_key)

        # Gemini Live model
        self.model = "gemini-3.8-live"

        self.state_manager = StateManager()


    async def run(self):

        print("[KIT] Connecting to Gemini Live...")

        microphone = Microphone()
        playback = AudioPlayback()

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

                print("[KIT] Connected successfully!")
                print("[KIT] Continuous conversation started.")
                print("[KIT] Press CTRL+C to stop.\n")

                while True:

                    # KIT starts listening
                    self.state_manager.set_state(State.LISTENING)

                    audio_queue = asyncio.Queue()

                    async def send_audio():

                        recording_task = asyncio.create_task(
                            microphone.stream_to_queue(
                                audio_queue,
                                duration=5
                            )
                        )

                        while True:

                            chunk = await audio_queue.get()

                            if chunk is None:
                                break

                            await session.send_realtime_input(
                                audio=types.Blob(
                                    data=chunk,
                                    mime_type="audio/pcm;rate=16000"
                                )
                            )

                        await recording_task

                        await session.send_realtime_input(
                            audio_stream_end=True
                        )

                    send_task = asyncio.create_task(send_audio())

                    audio_chunks = []

                    print("[KIT] Listening...")

                    async for response in session.receive():

                        content = response.server_content

                        if content is None:
                            continue

                        # Collect generated audio
                        if content.model_turn:
                            for part in content.model_turn.parts:
                                if part.inline_data:
                                    audio_chunks.append(
                                        part.inline_data.data
                                    )

                        # Display transcription
                        if content.output_transcription:
                            print(
                                content.output_transcription.text,
                                end="",
                                flush=True
                            )

                        # Gemini has completed its response
                        if content.turn_complete:
                            break

                    await send_task

                    print("\n")

                    # KIT is processing the response
                    self.state_manager.set_state(State.THINKING)

                    # KIT starts speaking
                    if audio_chunks:

                        self.state_manager.set_state(State.SPEAKING)

                        print("[KIT] Speaking...")

                        playback.play(b"".join(audio_chunks))

                    # The next iteration will return KIT to LISTENING

        except KeyboardInterrupt:
            print("\n[KIT] Shutting down...")

        finally:
            self.state_manager.set_state(State.RESTING)
            await self.client.aio.aclose()


async def main():
    gemini = GeminiLive()
    await gemini.run()


if __name__ == "__main__":
    asyncio.run(main())
