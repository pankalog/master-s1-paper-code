import json
import random
from typing import Any, Dict, List


class DataBuilder:
    def __init__(self, config: Dict[str, Any]):
        self.config = config

    def __call__(self, *args, **kwargs):
        raise NotImplementedError


def register_data_builder(name: str):
    def decorator(cls):
        return cls
    return decorator


@register_data_builder("openremote_mermaid_builder")
class OpenRemoteMermaidBuilder(DataBuilder):


    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        # Load grounding docs
        with open("openremote_generation/grounding_docs.md", "r") as f:
            self.grounding_docs = f.read()

    def __call__(self, seed_example: Dict[str, Any]) -> Dict[str, Any]:
        prompt = self._construct_prompt(seed_example)

        generated_output = {
            "id": f"{seed_example['id']}_gen_{random.randint(1000, 9999)}",
            "prompt": f"Variation of: {seed_example['prompt']}",
            "openremote_context": seed_example['openremote_context'],
            "expected_mermaid": seed_example['expected_mermaid'],
            "expected_explanation": f"Generated explanation based on: {seed_example['expected_explanation']}",
            "tags": seed_example['tags'],
            "difficulty": seed_example['difficulty']
        }

        return generated_output

    def _construct_prompt(self, seed_example: Dict[str, Any]) -> str:
        return f"""
You are an expert software architect for OpenRemote.
Using the following context about OpenRemote:
{self.grounding_docs}

And these specific constraints:
{json.dumps(seed_example['openremote_context'], indent=2)}

Generate a Mermaid sequence diagram and a rationale for the following requirement:
"{seed_example['prompt']}"

Output format: JSON with keys 'mermaid' and 'explanation'.
"""

