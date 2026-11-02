from kit.core.skills import SkillManager
from kit.skills.lights import turn_on_lights
from kit.skills.lights import turn_off_lights

manager = SkillManager()

manager.register(
    name = "turn_on_lights",
    function = turn_on_lights,
    description = "Turn on the lights in bedroom."
)
manager.register(
    name = "turn_off_lights",
    function = turn_off_lights,
    description = "Turn off the lights in bedroom."
)

async def turn_on_lights():
    print("Lights turned on")
    return "Lights have been turned on"

async def turn_off_lights():
    print("Lights turned off")
    return "Lights have been turned off"