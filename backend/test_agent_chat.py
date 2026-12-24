import asyncio
from app.agent import chat_with_agent


async def main():

    token = input("Enter your access token: ").strip()

    history = []

    while True:

        message = input("\nYou: ").strip()

        if message.lower() in ["exit", "quit"]:
            print("Twiggy Genie: Goodbye!")
            break

        print("\nTwiggy Genie is thinking...\n")

        response, history = await chat_with_agent(
            token,
            message,
            history
        )

        print("Twiggy Genie:", response)


if __name__ == "__main__":
    asyncio.run(main())