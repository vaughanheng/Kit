import asyncio
from datetime import date

from kit.audio import microphone
from kit.core.state_manager import StateManager
from kit.core.states import State
from kit.core.memory import MemoryManager
from kit.core.notifications import NotificationScheduler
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
        self.notifications = NotificationScheduler(self.wake_word)
        self.last_greeting_date = None

        # Initialise Gemini
        self.gemini = GeminiLive(
            state_manager=self.state_manager,
            memory_manager=self.memory_manager
        )

    async def run(self):
        print("[SYSTEM] KIT is online!")
        self.state_manager.set_state(State.RESTING)

        while True:

            # Wait here until the wake word is detected.
            print("[SYSTEM] Waiting for wake word.\n")
            await asyncio.to_thread(self.wake_word.listen)

            today = date.today()
            if self.last_greeting_date != today:
                greeting = "Good evening, Sir. How can I help you?"
                self.last_greeting_date = today
            else:
                greeting = "Yes, sir."

            gemini = GeminiLive(
                state_manager=self.state_manager,
                memory_manager=self.memory_manager,
                notification_scheduler=self.notifications,
                greeting=greeting,
            )

            await gemini.run()

            # Let the ending speech and any buffered microphone audio pass
            # before wake-word detection resumes.
            await asyncio.sleep(2)
            self.wake_word.model.reset()
