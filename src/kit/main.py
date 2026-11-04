import asyncio

from kit.core.controller import AssistantController

async def main():

    controller = AssistantController()

    try:
        await controller.run()
    except asyncio.CancelledError:
        print("[SYSTEM]: Shutting down...")

if __name__ == "__main__":
    asyncio.run(main())
