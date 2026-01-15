# SLS Game Server

Slay the Spire Game Server - A battle simulator and orchestrator that implements the A2A (Agent-to-Agent) protocol.

## Overview

The SLS Game Server is responsible for:
- Simulating Slay the Spire battles using the [`slay_the_spire_gym`](https://github.com/dosydon/slay_the_spire_gym) library
- Orchestrating player agents by sending battle states and receiving action decisions
- Implementing the A2A protocol for agent communication
- Managing battle lifecycle and state tracking

## Installation

### From Source

```bash
# Install dependencies
pip install -e .
```

### Using Docker

```bash
docker build -t sls-game-server -f Dockerfile .
```

## Usage

### Running the Server

```bash
# Basic usage
python -m sls_game_server.game_server

# With custom settings
python -m sls_game_server.game_server \
  --host 0.0.0.0 \
  --port 9009 \
  --env-name jaw_worm \
  --max-steps 20
```

### Command Line Arguments

- `--host`: Host to bind the server (default: `0.0.0.0`)
- `--port`: Port to bind the server (default: `9009`)
- `--card-url`: URL to advertise in the agent card (default: `http://{host}:{port}/`)
- `--env-name`: Battle environment name (default: `jaw_worm`)
- `--max-steps`: Maximum number of steps per battle (default: `20`)

### Using Docker

```bash
docker run -p 9009:9009 sls-game-server
```

## A2A Protocol

The game server implements the A2A protocol and accepts evaluation requests in the following format:

```json
{
  "participants": {
    "player": "http://player-server:9010"
  },
  "config": {
    "env_name": "jaw_worm",
    "max_steps": 20,
    "num_trials": 3
  }
}
```

### Available Environments

The game server supports the following enemy encounters from Slay the Spire. Environment names must be specified in lowercase with underscores:

- **`jaw_worm`** - A simple starter enemy with moderate attacks and block. Good for testing basic mechanics.

- **`cultist`** - Gains 3 Strength at the end of each turn. Threat increases over time. Test your ability to defeat scaling enemies quickly.

- **`gremlin_nob`** - Has 82 HP and powerful attacks. Becomes enraged when you play Skills (gains 2 Strength). Requires strategic card play and avoiding Skills.

- **`lagavulin`** - An elite enemy with 109-115 HP. Starts asleep for 3 turns, then uses Siphon Soul to debuff your Strength and Dexterity. Very tanky with high damage output. Test your endurance and damage output.

**Note:** Environment names must match exactly as shown above (lowercase with underscores). If an invalid environment name is provided, the server will fall back to the default `jaw_worm` environment.

### Server Behavior

The server will:
1. Parse the EvalRequest and validate configuration
2. For each trial:
   - Initialize a fresh battle with the specified environment
   - Send battle states to the player agent
   - Receive action decisions from the player agent
   - Execute actions and update battle state
3. Aggregate results across all trials
4. Return final results with:
   - Individual trial results (with full battle history)
   - Aggregated statistics (victory rate, mean/min/max/median rewards)
   - Performance metrics (mean/min/max steps)

## License

MIT

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
