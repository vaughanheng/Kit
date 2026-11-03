from kit.core.state_manager import StateManager
from kit.integrations.gemini_live import GeminiLive

class AssistantController:

    def __init__(self):

        # Manage KIT's overall state
        self.state_manager = StateManager()

        # Initialise Gemini
        self.gemini = GeminiLive(
            state_manager=self.state_manager
        )

    async def run(self):

        print("[SYSTEM] Starting assistant...")

        await self.gemini.run()
