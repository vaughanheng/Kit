from kit.core.states import State

class StateManager:

    def __init__(self):
        self.current_state = State.RESTING

    def set_state(self, new_state: State):

        if self.current_state == new_state:
            return

        print(
            f"[SYSTEM] {self.current_state.name} "
            f"-> {new_state.name}"
        )

        self.current_state = new_state

    def get_state(self):
        return self.current_state
