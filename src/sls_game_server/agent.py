from typing import Any
import re
from pydantic import BaseModel, HttpUrl, ValidationError
from a2a.server.tasks import TaskUpdater
from a2a.types import Message, TaskState, Part, TextPart, DataPart
from a2a.utils import get_message_text
from a2a.utils.artifact import new_data_artifact

from .messenger import Messenger

# Import Slay the Spire simulator
try:
    import slay_the_spire_gym
    from slay_the_spire_gym import Rng
    HAS_SIMULATOR = True
except ImportError:
    HAS_SIMULATOR = False
    print("Warning: slay_the_spire_gym module not found. Install it to use the simulator.")


class EvalRequest(BaseModel):
    """Request format sent by the AgentBeats platform to green agents."""
    participants: dict[str, HttpUrl] # role -> agent URL
    config: dict[str, Any]


class Agent:
    # Fill in: list of required participant roles, e.g. ["pro_debater", "con_debater"]
    required_roles: list[str] = []
    # Fill in: list of required config keys, e.g. ["topic", "num_rounds"]
    required_config_keys: list[str] = []

    def __init__(self, env_name: str = "jaw_worm", max_steps: int | None = 20):
        print(f"Initializing Agent with environment: {env_name}")
        if max_steps:
            print(f"Max steps per battle: {max_steps}")
        self.messenger = Messenger()
        self.env_name = env_name
        self.max_steps = max_steps
        self.step_count = 0
        # Initialize RNG for battle simulations
        self.rng = Rng() if HAS_SIMULATOR else None
        # Initialize Slay the Spire battle
        self.battle = None
        # Track battle history
        self.battle_history = []  # List of (action, battle_state) tuples
        if HAS_SIMULATOR:
            self._initialize_battle()

    def _initialize_battle(self):
        """Initialize a new battle using BattleBuilder with the configured environment."""
        try:
            # Try to use BattleBuilder.from_name if available
            self.battle = slay_the_spire_gym.BattleBuilder.from_name(self.env_name).build()
            print(f"Created battle using environment: {self.env_name}")
        except (AttributeError, ValueError) as e:
            # Fallback to default if BattleBuilder.from_name doesn't exist or env_name is invalid
            print(f"Warning: Could not create battle with env_name '{self.env_name}': {e}")
            print("Falling back to default Jaw Worm battle")
            self.battle = slay_the_spire_gym.Battle.new_default()

        # Reset battle history
        self.battle_history = []

    def _get_enemy_info(self, enemy_name: str) -> str:
        """Get strategic information about an enemy based on ENEMIES.md."""
        enemy_info = {
            "Cultist": "Ritual: Gains 3 Strength at the end of each turn. Incantation attack deals 6 damage. Threat grows over time.",
            "Jaw Worm": "Chomp: 11 damage. Thrash: 7 damage + 5 Block. Bellow: Gains 3 Strength + 6 Block. Can become very tanky.",
            "Acid Slime (L)": "Lick: Applies 1 Weak. Tackle: 10 damage. Corrosive Spit: Deals 7 damage + adds Slimed to discard. Splits into 2 smaller slimes on death.",
            "Acid Slime (M)": "Lick: Applies 1 Weak. Tackle: 8 damage. Corrosive Spit: Deals 7 damage + adds Slimed to discard.",
            "Spike Slime (L)": "Tackle: 10 damage. Flame Tackle: 16 damage + adds Slimed to discard. Frail: Inflicts 2 Frail at 50% HP. Splits into 2 smaller slimes on death.",
            "Spike Slime (M)": "Tackle: 8 damage. Flame Tackle: 12 damage + adds Slimed to discard.",
            "Looter": "Mug: 10 damage + steals 15 gold. Lunge: 12 damage. Smoke Bomb: Escapes at 50% HP. Aggressive early game threat.",
            "Blue Slaver": "Stab: 12 damage. Rake: 7 damage + applies 1 Weak. Entangle: Prevents all Block next turn. Can disable defensive strategies.",
            "Red Slaver": "Stab: 13 damage. Scrape: 8 damage + applies 2 Vulnerable. Entangle: Prevents all Block next turn. High burst damage potential.",
            "Fungi Beast": "Bite: 6 damage. Grow: Gains 3 Strength. Becomes dangerous if not killed quickly.",
            "Gremlin Nob": "Skull Bash: 6 damage. Bellow: Gains 2 Strength + 3 Vulnerable. Enrage: Gains 2 Strength when player plays Skills. Avoid using Skills!",
            "Fat Gremlin": "Smash: 4 damage. Weak: Applies 1 Weak.",
            "Mad Gremlin": "Scratch: 4 damage. Becomes enraged and attacks more when damaged.",
            "Shield Gremlin": "Protect: Gives other enemies 7 Block. Shield Bash: 6 damage. Priority target in multi-enemy fights.",
            "Sneaky Gremlin": "Puncture: 9 damage. Can become dangerous in groups.",
            "Gremlin Wizard": "Charging: Buffs enemies with Strength. Priority target to prevent enemy scaling.",
            "Lagavulin": "Starts Asleep for 3 turns. Siphon Soul: -1 Strength + -1 Dexterity. Attack: 18 damage. Very tanky (109-115 HP). Debuff stacks up quickly.",
            "Sentry": "Beam: 9 damage + Dazes. Bolt: 45 damage (only if it has Artifact). Remove Artifact quickly!",
            "Slime Boss": "Slam: 35 damage. Goop Spray: Adds Slimed to draw pile. Prepare: Next attack deals 30 damage. Splits into 5 slimes at 50% HP.",
            "Hexaghost": "Activate: Powers up Beam attacks. Sear: 6 damage + burns. Tackle: 5 damage. Inflame: Gains 2 Strength + 6 Block. Deflects first 12 unblocked Attack damage. Complex pattern with turn-based moves."
        }
        return enemy_info.get(enemy_name, "")

    def get_battle_state_description(self) -> str:
        """Get a formatted description of the current battle state."""
        if not self.battle:
            return "No battle initialized."

        lines = []
        lines.append("="*60)
        lines.append("BATTLE STATE")
        lines.append("="*60)

        # Player state
        player = self.battle.get_player()
        lines.append(f"\nPLAYER:")
        lines.append(f"  HP: {player.hp}/{player.max_hp}")
        lines.append(f"  Energy: {player.energy}")
        lines.append(f"  Block: {player.block}")
        lines.append(f"  Strength: {player.strength}")
        if player.dexterity != 0:
            lines.append(f"  Dexterity: {player.dexterity}")

        # Enemy state
        enemies = self.battle.get_enemies()
        lines.append(f"\nENEMIES ({len(enemies)}):")
        for i, enemy in enumerate(enemies):
            status_effects = []
            if enemy.weak > 0:
                status_effects.append(f"Weak({enemy.weak})")
            if enemy.vulnerable > 0:
                status_effects.append(f"Vulnerable({enemy.vulnerable})")
            status_str = " | ".join(status_effects) if status_effects else ""

            lines.append(f"  [{i}] {enemy.name}:")
            lines.append(f"      HP: {enemy.hp} | Block: {enemy.block} | Str: {enemy.strength}")
            if status_str:
                lines.append(f"      Status: {status_str}")

            # Add enemy's next move if available
            next_move = self.battle.get_enemy_next_move(i)
            if next_move:
                lines.append(f"      Next Move: {next_move}")

            # Add enemy info from ENEMIES.md
            enemy_info = self._get_enemy_info(enemy.name)
            if enemy_info:
                lines.append(f"      Info: {enemy_info}")

        # Deck info
        lines.append(f"\nDECK INFO:")
        lines.append(f"  Draw Pile: {self.battle.draw_pile_size} cards")
        lines.append(f"  Discard Pile: {self.battle.discard_pile_size} cards")

        # Hand
        hand = self.battle.get_hand()
        lines.append(f"\nHAND ({len(hand)} cards):")
        for i, card in enumerate(hand):
            upgrade_marker = "+" if card.is_upgraded() else ""
            # card.name is an attribute (PyO3 getter), not a callable
            lines.append(f"  [{i}] {card.name}{upgrade_marker} (Cost: {card.cost}, Type: {card.card_type()})")

        # Available actions
        actions = self.battle.get_available_actions()
        lines.append(f"\nAVAILABLE ACTIONS ({len(actions)}):")
        for i, action in enumerate(actions):
            lines.append(f"  [{i}] {action}")

        lines.append("="*60)
        return "\n".join(lines)

    def _create_battle_state_artifact(self, name: str, include_reward: bool = False):
        """Create Artifact with serialized battle state.

        Args:
            name: Name for the artifact (should be unique per step)
            include_reward: If True, include reward data (for battle end)

        Returns:
            Artifact containing battle state JSON and optional reward data
        """
        data = {"battle_state": self.battle.to_json()}

        if include_reward:
            player = self.battle.get_player()
            current_hp = player.hp
            battle_over = self.battle.is_battle_over()
            max_steps_reached = self.max_steps and self.step_count >= self.max_steps

            data.update({
                "reward": current_hp,
                "battle_outcome": "max_steps" if max_steps_reached and not battle_over
                                else ("victory" if current_hp > 0 else "defeat"),
                "final_hp": current_hp,
                "max_hp": player.max_hp,
                "steps_taken": self.step_count,
                "env_name": self.env_name,
                "max_steps": self.max_steps,
                "history": self.battle_history
            })

        return new_data_artifact(
            name=name,
            data=data,
            description="Complete battle state with reward information"
        )

    def execute_action_by_index(self, action_index: int) -> str:
        """Execute a battle action by its index in the available actions list."""
        if not self.battle:
            return "Error: No battle initialized"

        try:
            # Get available actions
            actions = self.battle.get_available_actions()

            if action_index < 0 or action_index >= len(actions):
                return f"Error: Invalid action index {action_index}. Valid range: 0-{len(actions)-1}"

            # Save battle state before action
            battle_state_before = self.battle.to_json()

            # Get the action and execute it
            action = actions[action_index]
            result = self.battle.eval_action(action, self.rng)

            # Record action and resulting state in history
            self.battle_history.append({
                "step": self.step_count,
                "action": str(action),
                "action_index": action_index,
                "battle_state_before": battle_state_before,
                "battle_state_after": self.battle.to_json()
            })

            # Format result with action description
            action_desc = str(action)
            return f"Executed {action_desc}. Result: {result}"

        except Exception as e:
            return f"Error executing action: {str(e)}"

    def validate_request(self, request: EvalRequest) -> tuple[bool, str]:
        # Validate that there is a player in participants
        if "player" not in request.participants:
            return False, "Missing required participant: player"

        #missing_roles = set(self.required_roles) - set(request.participants.keys())
        #if missing_roles:
        #    return False, f"Missing roles: {missing_roles}"

        #missing_config_keys = set(self.required_config_keys) - set(request.config.keys())
        #if missing_config_keys:
        #    return False, f"Missing config keys: {missing_config_keys}"

        # Validate env_name in config if provided
        if "env_name" in request.config:
            env_name = request.config["env_name"]
            if not isinstance(env_name, str) or not env_name.strip():
                return False, "env_name must be a non-empty string"

        # Validate max_steps in config if provided
        if "max_steps" in request.config:
            max_steps = request.config["max_steps"]
            if not isinstance(max_steps, int) or max_steps <= 0:
                return False, "max_steps must be a positive integer"

        # Validate num_trials in config if provided
        if "num_trials" in request.config:
            num_trials = request.config["num_trials"]
            if not isinstance(num_trials, int) or num_trials <= 0:
                return False, "num_trials must be a positive integer"

        return True, "ok"

    async def run_battle_loop(self, player_url: str, updater: TaskUpdater) -> dict[str, Any]:
        """Run the full battle loop by calling the MCTS player agent for each decision.

        Args:
            player_url: URL of the MCTS player agent
            updater: Task updater for sending progress updates

        Returns:
            dict with battle results (reward, outcome, steps, etc.)
        """
        print("\n" + "="*60)
        print("SERVER: Starting battle loop")
        print(f"SERVER: Player agent URL: {player_url}")
        print("="*60)

        # Reset step counter
        self.step_count = 0

        # Battle loop
        while True:
            self.step_count += 1
            print(f"\n SERVER: Turn {self.step_count}/{self.max_steps if self.max_steps else 'unlimited'}")

            # Get current battle state
            battle_state_desc = self.get_battle_state_description()
            battle_json = self.battle.to_json()

            # Create message with battle state including JSON artifact
            import json as json_module
            battle_state_data = {"battle_state": battle_json}

            battle_message = f"""# Turn {self.step_count}

{battle_state_desc}

Choose your next action to maximize remaining HP.

Battle state JSON:
{json_module.dumps(battle_state_data, indent=2)}"""

            # Send battle state to player agent
            print(f"SERVER: Sending battle state to player agent...")
            try:
                player_response = await self.messenger.talk_to_agent(
                    message=battle_message,
                    url=player_url,
                    timeout=600  # 10 minutes for MCTS computation
                )
                print(f"SERVER: Player response: {player_response}")
            except Exception as e:
                print(f"SERVER: Error calling player agent: {e}")
                return {
                    "reward": 0,
                    "battle_outcome": "error",
                    "error": str(e),
                    "steps_taken": self.step_count,
                    "env_name": self.env_name,
                    "max_steps": self.max_steps
                }

            # Parse action from player response
            action_match = re.search(r'action\s+(\d+)', player_response, re.IGNORECASE)
            if not action_match:
                print(f"SERVER: Could not parse action from player response")
                return {
                    "reward": 0,
                    "battle_outcome": "error",
                    "error": "Invalid action format from player",
                    "steps_taken": self.step_count,
                    "env_name": self.env_name,
                    "max_steps": self.max_steps
                }

            action_index = int(action_match.group(1))
            print(f"SERVER: Player chose action {action_index}")

            # Execute the action
            result = self.execute_action_by_index(action_index)
            print(f"SERVER: Action result: {result}")

            # Check if battle is over
            battle_over = self.battle.is_battle_over() if self.battle else True
            max_steps_reached = self.max_steps and self.step_count >= self.max_steps

            if battle_over or max_steps_reached:
                # Battle ended
                player = self.battle.get_player()
                current_hp = player.hp

                if max_steps_reached and not battle_over:
                    outcome = "max_steps"
                elif current_hp > 0:
                    outcome = "victory"
                else:
                    outcome = "defeat"

                print(f"\nSERVER: Battle ended - {outcome}")
                print(f"SERVER: Final HP: {current_hp}/{player.max_hp}")
                print(f"SERVER: Steps taken: {self.step_count}")

                return {
                    "reward": current_hp,
                    "battle_outcome": outcome,
                    "final_hp": current_hp,
                    "max_hp": player.max_hp,
                    "steps_taken": self.step_count,
                    "env_name": self.env_name,
                    "max_steps": self.max_steps
                }

            # Don't send status updates mid-loop - causes queue to close
            # Just log progress
            print(f"SERVER: Turn {self.step_count} complete, continuing...")

    async def run_multiple_battles(self, player_url: str, updater: TaskUpdater, num_trials: int) -> dict[str, Any]:
        """Run multiple battle trials and aggregate results.

        Args:
            player_url: URL of the player agent
            updater: Task updater for sending progress updates
            num_trials: Number of trials to run

        Returns:
            dict with aggregated results across all trials
        """
        print("\n" + "="*60)
        print(f"SERVER: Starting {num_trials} trial(s)")
        print("="*60)

        trial_results = []

        for trial_num in range(1, num_trials + 1):
            print(f"\nSERVER: ===== Trial {trial_num}/{num_trials} =====")

            # Initialize fresh battle for this trial
            self.step_count = 0
            self._initialize_battle()

            # Run single battle
            try:
                result = await self.run_battle_loop(player_url, updater)
                result["trial_number"] = trial_num
                # Save the battle history for this trial before resetting
                result["history"] = self.battle_history.copy()
                trial_results.append(result)

                # Send progress update
                outcome = result.get("battle_outcome", "unknown")
                reward = result.get("reward", 0)
                print(f"SERVER: Trial {trial_num}/{num_trials} completed - {outcome}, {reward} HP")

            except Exception as e:
                print(f"SERVER: Trial {trial_num}/{num_trials} failed with error: {e}")
                trial_results.append({
                    "trial_number": trial_num,
                    "reward": 0,
                    "battle_outcome": "error",
                    "error": str(e),
                    "steps_taken": 0,
                    "env_name": self.env_name,
                    "max_steps": self.max_steps
                })

        # Aggregate results
        aggregated = self.aggregate_trial_results(trial_results)
        return aggregated

    def aggregate_trial_results(self, trial_results: list[dict]) -> dict[str, Any]:
        """Aggregate results from multiple trials.

        Args:
            trial_results: List of individual trial results

        Returns:
            dict with aggregated statistics and individual trial results
        """
        num_trials = len(trial_results)
        successful_trials = [r for r in trial_results if r.get("battle_outcome") != "error"]

        # Calculate outcome statistics
        victories = [r for r in successful_trials if r.get("battle_outcome") == "victory"]
        defeats = [r for r in successful_trials if r.get("battle_outcome") == "defeat"]
        max_steps_reached = [r for r in successful_trials if r.get("battle_outcome") == "max_steps"]

        # Calculate reward statistics
        rewards = [r.get("reward", 0) for r in successful_trials]
        steps_list = [r.get("steps_taken", 0) for r in successful_trials]

        aggregated = {
            "env_name": self.env_name,
            "num_trials": num_trials,
            "successful_trials": len(successful_trials),
            "victories": len(victories),
            "defeats": len(defeats),
            "max_steps_reached": len(max_steps_reached),
            "victory_rate": len(victories) / len(successful_trials) if successful_trials else 0,
        }

        # Add statistics if we have successful trials
        if rewards:
            aggregated.update({
                "mean_reward": sum(rewards) / len(rewards),
                "min_reward": min(rewards),
                "max_reward": max(rewards),
                "median_reward": sorted(rewards)[len(rewards) // 2],
            })
        else:
            aggregated.update({
                "mean_reward": 0,
                "min_reward": 0,
                "max_reward": 0,
                "median_reward": 0,
            })

        # Add step statistics
        if steps_list:
            aggregated.update({
                "mean_steps": sum(steps_list) / len(steps_list),
                "min_steps": min(steps_list),
                "max_steps": max(steps_list),
            })
        else:
            aggregated.update({
                "mean_steps": 0,
                "min_steps": 0,
                "max_steps": 0,
            })

        # Include individual trial results
        aggregated["trial_results"] = trial_results

        return aggregated

    async def run(self, message: Message, updater: TaskUpdater) -> None:
        """Implement your agent logic here.

        Args:
            message: The incoming message
            updater: Report progress (update_status) and results (add_artifact)

        Use self.messenger.talk_to_agent(message, url) to call other agents.
        """
        print("\n" + "="*60)
        print("SERVER: Received new request")
        print("="*60)

        # Check if simulator is available
        if not HAS_SIMULATOR:
            error_msg = "Slay the Spire simulator not available. Please install slay_the_spire_gym."
            message = updater.new_agent_message(parts=[TextPart(text=error_msg)])
            await updater.reject(message)
            return

        # Get the incoming message text
        incoming_text = get_message_text(message)
        print(f"SERVER: Incoming message: {incoming_text[:200]}...")

        # Try to parse as EvalRequest
        try:
            import json
            eval_request = EvalRequest.model_validate_json(incoming_text)
            print(f"SERVER: Detected EvalRequest")
            print(f"SERVER: Participants: {eval_request.participants}")
            print(f"SERVER: Config: {eval_request.config}")

            # Get player URL
            player_url = None
            if "player" in eval_request.participants:
                player_url = str(eval_request.participants["player"])

            if not player_url:
                error_msg = "No player found in participants"
                print(f"SERVER: ERROR - {error_msg}")
                response_message = updater.new_agent_message(parts=[TextPart(text=error_msg)])
                await updater.reject(message=response_message)
                return

            print(f"SERVER: Using player at {player_url}")

            # Read config from EvalRequest
            env_name = eval_request.config.get("env_name", self.env_name)
            max_steps = eval_request.config.get("max_steps", self.max_steps)
            num_trials = eval_request.config.get("num_trials", 1)

            print(f"SERVER: Using config - env_name: {env_name}, max_steps: {max_steps}, num_trials: {num_trials}")

            # Update instance variables with config values
            self.env_name = env_name
            self.max_steps = max_steps

            # Run multiple battles
            print(f"SERVER: Initializing {num_trials} trial(s)")
            self.step_count = 0

            # Run the battle(s)
            battle_results = await self.run_multiple_battles(player_url, updater, num_trials)

            # Create final response with aggregated results
            result_message = f"""# Battles Complete

**Trials:** {battle_results['num_trials']}
**Successful:** {battle_results['successful_trials']}
**Victories:** {battle_results['victories']}
**Victory Rate:** {battle_results['victory_rate']:.1%}

## Performance Metrics

**Mean Reward:** {battle_results['mean_reward']:.1f} HP
**Min Reward:** {battle_results['min_reward']} HP
**Max Reward:** {battle_results['max_reward']} HP
**Median Reward:** {battle_results['median_reward']} HP

**Mean Steps:** {battle_results['mean_steps']:.1f}
**Min Steps:** {battle_results['min_steps']}
**Max Steps:** {battle_results['max_steps']}
"""

            # Add aggregated results artifact
            import json
            aggregated_artifact = new_data_artifact(
                name="Aggregated Trial Results",
                data=battle_results,
                description="Aggregated statistics across all trials"
            )
            await updater.add_artifact(parts=aggregated_artifact.parts, name=aggregated_artifact.name)

            response_message = updater.new_agent_message(parts=[TextPart(text=result_message)])
            await updater.complete(message=response_message)
            return

        except (json.JSONDecodeError, ValidationError):
            # Not an EvalRequest, continue with normal flow
            pass

        # Check if this is an action message (looking for action index)
        action_match = re.search(r'action\s+(\d+)', incoming_text, re.IGNORECASE)
        if action_match:
            # Increment step count
            self.step_count += 1
            print(f"SERVER: Step {self.step_count}/{self.max_steps if self.max_steps else 'unlimited'}")

            action_index = int(action_match.group(1))
            print(f"SERVER: Executing action {action_index}")

            # Execute the action
            result = self.execute_action_by_index(action_index)
            print(f"\nSERVER: Action result: {result}")

            # Check if battle is over
            battle_over = self.battle.is_battle_over() if self.battle else True
            print(f"SERVER: Battle over? {battle_over}")

            # Check if max steps reached
            max_steps_reached = self.max_steps and self.step_count >= self.max_steps
            if max_steps_reached:
                print(f"SERVER: Maximum steps ({self.max_steps}) reached")

            # Get new battle state
            battle_state = self.get_battle_state_description()
            print("\nSERVER: Battle state:")
            print(battle_state)

            # Create response message
            if battle_over or max_steps_reached:
                player = self.battle.get_player()
                current_hp = player.hp

                if max_steps_reached and not battle_over:
                    outcome = f"MAX STEPS REACHED! Battle ended after {self.max_steps} steps.\n\nReward: {current_hp} HP remaining"
                elif player.hp > 0:
                    outcome = f"VICTORY! You defeated all enemies!\n\nReward: {current_hp} HP remaining"
                else:
                    outcome = f"DEFEAT! You were defeated.\n\nReward: 0 HP"

                full_message = f"""# Action Executed

{result}

{outcome}

{battle_state}

---
**Reward:** {current_hp}
"""
                # Add battle state and reward as artifact
                battle_state_artifact = self._create_battle_state_artifact(
                    name=f"battle_state_step_{self.step_count}",
                    include_reward=True
                )
                await updater.add_artifact(parts=battle_state_artifact.parts, name=battle_state_artifact.name)
                print(f"\nSERVER: Battle ended. Sending reward: {current_hp} HP")
                if max_steps_reached and not battle_over:
                    print(f"SERVER: Outcome: max_steps_reached")
                else:
                    print(f"SERVER: Outcome: {'victory' if current_hp > 0 else 'defeat'}")
                response_message = updater.new_agent_message(parts=[TextPart(text=full_message)])
                await updater.complete(message=response_message)
                return
            else:
                full_message = f"""# Action Executed

{result}

{battle_state}

**Remember:** Defeat all enemies while maximizing remaining HP. Choose your next action wisely!
"""

            battle_state_artifact = self._create_battle_state_artifact(
                name=f"battle_state_step_{self.step_count}",
                include_reward=False
            )
            await updater.add_artifact(parts=battle_state_artifact.parts, name=battle_state_artifact.name)
            response_message = updater.new_agent_message(parts=[TextPart(text=full_message)])
            await updater.update_status(state=TaskState.working, message=response_message, final=True)
            return

        # Otherwise, initialize a new battle
        print("SERVER: Initializing new battle")
        self.step_count = 0  # Reset step counter for new battle
        self._initialize_battle()

        # Get battle state
        battle_state = self.get_battle_state_description()
        print("\nSERVER: Initial battle state:")
        print(battle_state)

        # Combine into a single message
        full_message = f"""# Slay the Spire Battle Started

{battle_state}

You are playing as the Ironclad with a starter deck against a Jaw Worm.
The battle has just begun.

**OBJECTIVE:** Defeat all enemies while maximizing your remaining HP. Your performance will be evaluated based on how much HP you have when all enemies are defeated (or 0 if you are defeated). Higher remaining HP = better performance.
"""

        # Send the battle state with serialized data
        battle_state_artifact = self._create_battle_state_artifact(
            name=f"battle_state_step_0",
            include_reward=False
        )
        await updater.add_artifact(parts=battle_state_artifact.parts, name=battle_state_artifact.name)
        response_message = updater.new_agent_message(parts=[TextPart(text=full_message)])

        # Update status (keep task working for battle continuation)
        print("SERVER: Sending initial battle state to client")
        await updater.update_status(state=TaskState.working, message=response_message, final=True)
