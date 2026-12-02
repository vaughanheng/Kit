class SkillManager:

    def __init__(self):
        self.skills = {}

    def register(self, name, function, description):
        self.skills[name] = {
            'function': function,
            'description': description,
            'parameters': {"type": "OBJECT", "properties": {}},
        }

    def register_tool(self, name, function, description, parameters):
        self.skills[name] = {
            "function": function,
            "description": description,
            "parameters": parameters,
        }

    async def execute(self, name, **kwargs):
        skill = self.skills.get(name)

        if not skill:
            return f"Skill {name} not found"

        result = skill["function"](**kwargs)

        if hasattr(result, '__await__'):
            result = await result

        return result

    def get_skills(self):
        return self.skills
