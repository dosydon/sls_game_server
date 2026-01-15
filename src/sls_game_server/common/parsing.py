"""
Parsing utilities for battle state and artifacts.
"""

import re
from a2a.types import DataPart


def parse_available_actions(text: str) -> list[str]:
    """Parse available actions from the battle state message.

    Args:
        text: Battle state text containing AVAILABLE ACTIONS section

    Returns:
        List of action strings
    """
    actions = []
    in_actions_section = False

    for line in text.split('\n'):
        if 'AVAILABLE ACTIONS' in line:
            in_actions_section = True
            continue
        if in_actions_section:
            if line.startswith('='):
                break
            # Match lines like "  [0] PlayCard(card_index=0, target=Player)"
            match = re.match(r'\s*\[\d+\]\s*(.+)$', line)
            if match:
                actions.append(match.group(1))

    return actions


def extract_battle_state_from_task(task) -> tuple[str | None, dict | None]:
    """Extract battle state JSON from task artifacts.

    Args:
        task: The completed task object that may contain artifacts

    Returns:
        Tuple of (battle_state_json_string, reward_dict) or (None, None) if not found
    """
    if not task or not hasattr(task, 'artifacts') or not task.artifacts:
        return None, None

    # Look for the artifact named "Battle State"
    for artifact in task.artifacts:
        if artifact.name == "Battle State":
            # Extract data from the first part (DataPart)
            if artifact.parts and len(artifact.parts) > 0:
                part = artifact.parts[0]
                if hasattr(part, 'root') and isinstance(part.root, DataPart):
                    data = part.root.data
                    battle_state = data.get("battle_state")

                    # Extract reward info if available
                    reward_info = None
                    if "reward" in data:
                        reward_info = {
                            "reward": data.get("reward"),
                            "battle_outcome": data.get("battle_outcome"),
                            "final_hp": data.get("final_hp"),
                            "max_hp": data.get("max_hp"),
                            "steps_taken": data.get("steps_taken")
                        }

                    return battle_state, reward_info

    return None, None
