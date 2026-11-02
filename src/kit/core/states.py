from enum import Enum, auto

class State(Enum):
    RESTING = auto()
    LISTENING = auto()
    THINKING = auto()
    SPEAKING = auto()
    INTERRUPTED = auto()
    EXECUTING_SKILL = auto()
    ERROR = auto()