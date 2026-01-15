import argparse
import uvicorn

from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentSkill,
)

from .executor import Executor


def main():
    parser = argparse.ArgumentParser(description="Run the A2A Slay the Spire game server.")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host to bind the server")
    parser.add_argument("--port", type=int, default=9009, help="Port to bind the server")
    parser.add_argument("--card-url", type=str, help="URL to advertise in the agent card")
    parser.add_argument("--env-name", type=str, default="jaw_worm",
                        help="Battle environment name (e.g., 'cultist', 'jaw_worm'). Default: jaw_worm")
    parser.add_argument("--max-steps", type=int, default=20,
                        help="Maximum number of steps allowed per battle (default: 20)")
    args = parser.parse_args()

    print(f"Starting Slay the Spire Game Server with environment: {args.env_name}")
    print(f"Maximum steps per battle: {args.max_steps}")

    # Fill in your agent card
    # See: https://a2a-protocol.org/latest/tutorials/python/3-agent-skills-and-card/

    skill = AgentSkill(
        id="slay_the_spire_battle",
        name="Slay the Spire Battle Simulator",
        description="Simulates Slay the Spire battles and orchestrates player agents",
        tags=["game", "battle-simulator", "slay-the-spire"],
        examples=[]
    )

    agent_card = AgentCard(
        name="sls_game_server",
        description="Slay the Spire Game Server - Simulates battles and evaluates player agents",
        url=args.card_url or f"http://{args.host}:{args.port}/",
        version='1.0.0',
        default_input_modes=['text'],
        default_output_modes=['text'],
        capabilities=AgentCapabilities(streaming=True),
        skills=[skill]
    )

    request_handler = DefaultRequestHandler(
        agent_executor=Executor(env_name=args.env_name, max_steps=args.max_steps),
        task_store=InMemoryTaskStore(),
    )
    server = A2AStarletteApplication(
        agent_card=agent_card,
        http_handler=request_handler,
    )
    uvicorn.run(server.build(), host=args.host, port=args.port)


if __name__ == '__main__':
    main()
