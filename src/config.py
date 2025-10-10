from pathlib import Path

import yaml

from src.config_schema import Settings

settings: Settings = Settings.from_streamlit()

with (Path(__file__).parent.parent / "prompts.yaml").open() as f:
    prompts = yaml.safe_load(f)
