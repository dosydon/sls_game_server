"""
Action selection utilities for SLS Game Server.
"""

import aioconsole


async def choose_action_interactive(actions: list[str]) -> int | None:
    """Prompt user to choose an action interactively via stdin.

    Args:
        actions: List of available action strings

    Returns:
        Index of the chosen action, or None if user wants to quit
    """
    while True:
        try:
            choice = await aioconsole.ainput("\nEnter action number (or 'q' to quit): ")
            choice = choice.strip().lower()

            if choice in ['q', 'quit', 'exit']:
                return None

            action_index = int(choice)
            if 0 <= action_index < len(actions):
                return action_index
            else:
                print(f"Invalid action. Please choose 0-{len(actions)-1}")
        except ValueError:
            print("Please enter a valid number")
        except EOFError:
            return None
