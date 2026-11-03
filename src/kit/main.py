import asyncio

from kit.core.controller import AssistantController

async def main():

    controller = AssistantController()

    await controller.run()


if __name__ == "__main__":
    asyncio.run(main())
