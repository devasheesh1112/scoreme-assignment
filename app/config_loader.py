import yaml
from pathlib import Path

CONFIG_DIR = Path(__file__).parent.parent / "configs"


def load_workflow_config(workflow_id: str) -> dict:
    config_path = CONFIG_DIR / f"{workflow_id}.yaml"
    if not config_path.exists():
        raise FileNotFoundError(f"No config found for workflow: {workflow_id}")
    with open(config_path, "r") as f:
        return yaml.safe_load(f)
