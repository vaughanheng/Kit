import json
from pathlib import Path

class MemoryManager:
    CATEGORIES = {
        "identity",
        "preferences",
        "projects",
        "relationships",
        "wishes",
        "notes"
    }

    def __init__(self):
        # Find the KIT project folder.
        project_root = Path(__file__).resolve().parents[3]

        # Location of the persistent memory file.
        self.memory_file = project_root / "src" / "memory" / "long_term.json"

        # Create the memory folder if it doesn't exist.
        self.memory_file.parent.mkdir(parents=True, exist_ok=True)

        # Load existing memories.
        self.memories = self.load_memory()

    def load_memory(self):
        """Load memories from the JSON file."""

        if not self.memory_file.exists():
            return self._empty_memory()

        try:
            with self.memory_file.open("r", encoding="utf-8") as file:
                memories = json.load(file)

        except json.JSONDecodeError as error:
            raise RuntimeError(
                f"Memory file contains invalid JSON: {self.memory_file}"
            ) from error

        # Ensure all categories exist.
        for category in self.CATEGORIES:
            memories.setdefault(category, {})

        return memories

    def _empty_memory(self):
        """Create an empty memory structure."""

        return {
            category: {}
            for category in self.CATEGORIES
        }

    def save_memory(self):
        """Save current memories to the JSON file."""

        with self.memory_file.open("w", encoding="utf-8") as file:
            json.dump(
                self.memories,
                file,
                indent=4,
                ensure_ascii=False
            )

    def remember(self, key, value, category="notes"):
        """Add a new memory or update an existing one."""

        if category not in self.CATEGORIES:
            raise ValueError(f"Unknown memory category: {category}")

        if not key or not key.strip():
            raise ValueError("Memory key cannot be empty.")

        if not isinstance(value, str) or not value.strip():
            raise ValueError("Memory value must be a non-empty string.")

        self.memories[category][key] = value

        self.save_memory()

        print(f"[MEMORY] Saved: {key}")

    def recall(self, key, category=None):
        """Retrieve a memory by its key."""

        if category is not None:
            if category not in self.CATEGORIES:
                raise ValueError(f"Unknown memory category: {category}")

            return self.memories[category].get(key)

        # Search all categories if none was specified.
        for memories in self.memories.values():
            if key in memories:
                return memories[key]

        return None

    def forget(self, key, category=None):
        """Remove a memory."""

        categories = [category] if category else self.CATEGORIES

        for current_category in categories:
            if current_category not in self.CATEGORIES:
                raise ValueError(
                    f"Unknown memory category: {current_category}"
                )

            if key in self.memories[current_category]:
                del self.memories[current_category][key]
                self.save_memory()
                print(f"[MEMORY] Removed: {key}")
                return True

        return False

    def format_memories(self):
        """Format saved memories into text for Gemini."""

        sections = []

        for category, memories in self.memories.items():

            if not memories:
                continue

            sections.append(f"{category.upper()}:")

            for key, value in memories.items():
                sections.append(f"- {key}: {value}")

        if not sections:
            return "No saved memories yet."

        return "\n".join(sections)
