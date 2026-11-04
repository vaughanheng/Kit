import asyncio

from kit.core.state_manager import StateManager
from kit.core.states import State
from kit.core.memory import MemoryManager
from kit.integrations.gemini_live import GeminiLive
from kit.wakeword.detector import WakeWordDetector


class AssistantController:

    def __init__(self):

        # Manage KIT's overall state
        self.state_manager = StateManager()
        #Manage KIT's memory
        self.memory_manager = MemoryManager()
        #Initialise wake word detection
        self.wake_word = WakeWordDetector()

        # Initialise Gemini
        self.gemini = GeminiLive(
            state_manager=self.state_manager,
            memory_manager=self.memory_manager
        )

    async def run(self):
        print("[SYSTEM] KIT is online!")
        print("[SYSTEM] Waiting for wake word.\n")
        self.state_manager.set_state(State.RESTING)

        while True:

            # Wait here until the wake word is detected.
            await asyncio.to_thread(self.wake_word.listen)

            gemini = GeminiLive(
                state_manager=self.state_manager,
                memory_manager=self.memory_manager
            )

            await gemini.run()
