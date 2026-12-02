"""Persistent memory tools exposed to Gemini Live."""


def register(manager, memory):
    categories = ["identity", "preferences", "projects", "relationships", "wishes", "notes"]
    manager.register_tool("remember", lambda key, value, category="notes": _remember(memory, key, value, category), "Save or update a memory about the user.", {
        "type": "OBJECT", "properties": {"key": {"type": "STRING"}, "value": {"type": "STRING"}, "category": {"type": "STRING", "enum": categories}}, "required": ["key", "value"]})
    manager.register_tool("recall", lambda key, category=None: {"found": (value := memory.recall(key, category)) is not None, "value": value}, "Look up a saved memory by key, optionally within a category.", {
        "type": "OBJECT", "properties": {"key": {"type": "STRING"}, "category": {"type": "STRING", "enum": categories}}, "required": ["key"]})
    manager.register_tool("forget", lambda key, category=None: {"removed": memory.forget(key, category)}, "Remove a saved memory by key, optionally within a category.", {
        "type": "OBJECT", "properties": {"key": {"type": "STRING"}, "category": {"type": "STRING", "enum": categories}}, "required": ["key"]})


def _remember(memory, key, value, category):
    memory.remember(key, value, category)
    return {"saved": True}
