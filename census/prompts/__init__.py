from pathlib import Path

from census.lib.prompts import prompt_loader

load_prompt = prompt_loader(Path(__file__).parent)
