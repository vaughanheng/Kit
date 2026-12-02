import asyncio
from datetime import date

from kit.audio import microphone
from kit.core.state_manager import StateManager
from kit.core.states import State
from kit.core.memory import MemoryManager
from kit.core.notifications import NotificationScheduler
from kit.core.presence import PresenceMonitor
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
        self.presence = PresenceMonitor()
        self.last_greeting_date = None

        # Initialise Gemini
        self.gemini = GeminiLive(
            state_manager=self.state_manager,
            memory_manager=self.memory_manager
        )

    def is_user_home(self):
        """Check for the user's iPhone on the local Wi-Fi network."""
        return self.presence.was_home_within()

    def consume_home_arrival(self):
        return self.presence.consume_arrival()

    async def run(self):
        print("[SYSTEM] KIT is online!")
        self.state_manager.set_state(State.RESTING)

        while True:

            # Wait here until the wake word is detected.
            print("[SYSTEM] Waiting for wake word.\n")
            while True:
                try:
                    await asyncio.to_thread(self.wake_word.listen)
                    break
                except Exception as error:
                    print(f"[WAKEWORD] Microphone listener stopped: {error}. Retrying.")
                    self.wake_word.model.reset()
                    await asyncio.sleep(2)

            today = date.today()
            if self.consume_home_arrival():
                greeting = "Welcome home, Sir. How can I help you?"
            elif self.last_greeting_date != today:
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
