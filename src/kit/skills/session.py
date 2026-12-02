"""Current voice-session controls."""


def register(manager, end_requested):
    def end_conversation():
        end_requested.set()
        return {"ending": True, "instruction": "Say only 'Okay.' as your final spoken response, then finish the turn."}

    manager.register_tool(
        "end_conversation", end_conversation,
        "End the voice conversation when the user wants to stop, cancel, or disengage, including 'never mind', 'leave it', 'forget it', 'that's all', or goodbyes. Do not use when they continue or ask a follow-up.",
        {"type": "OBJECT", "properties": {}},
    )
