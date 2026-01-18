#!/usr/bin/env python3

import os
import yaml
import csv
import argparse
import json
from datetime import datetime
from typing import List, Dict, Any
from anthropic import Anthropic

MERMAID_PROMPT_TEMPLATE = """Generate a valid, syntactically correct MermaidJS UML sequence diagram based on the provided structured input:

    Input Format:
    - Purpose: Description of the diagram
    - Main Components: List of involved components
    - Interactions: Sequence of interactions

    General Guidelines:
    - Identify interactions between the Main Components, distinguishing requests (->>) and responses (-->>).
    - Structure participants in this order: Users -> Frontend (Mobile/Web) -> Backend (BFF, Middleware, SOR, DB).
    - Determine all the alternate cases needed, if-else, alt, and make sure they are all covered.
    - Make sure there is a response to every request.
    - Format API calls as REST API (e.g., `GET /asset`, `POST /alarm`).
    - Handle alternate flows (if, if-else, nested conditions) per MermaidJS syntax.
    - Ensure syntax correctness, covering all responses, error scenarios, and system failures.
    - Use activation (`activate` actor) and deactivation (`deactivate` actor) properly.
    - Add notes where applicable.

    MermaidJS Syntax Rules:
    - Begin with 'sequenceDiagram'.
    - Use 'participant ActorName' or 'participant Alias as Full Name' to introduce actors.
    - Activate ('activate') actors when they receive messages; deactivate ('deactivate') after responding.
    - Treat alternate case like "if{}", "if{} else {}", nested if statements has to be handled.
    - Ensure that any actor activated before an alternate flow must deactivate after it ends.
    - Follow structured handling of conditional cases (see Example).
    - Add notes over the actor only when required. Notes should address the question of "why". Notes can also be used to segregate groups of request/response flows. Example: `Note over Actor: notes content`
    - Respond only with the MermaidJS code, formatted as markdown. Do not include explanations or additional text.

    Example Input:
    Purpose: Client-Server Request Handling
    Main Components: Client (CT), Server (SR)
    Interactions:
    Client Action: The client sends a request with data (X) to the server.
    Server Processing:
        - The server receives the request and processes it.
        - If the request is valid, the server sends a successful response with data (Y).
        - If the request is invalid, the server returns an error message indicating invalid data.
    Response:
        - Upon successful processing, the client receives the requested data.
        - If an error occurs, the client is notified accordingly.

    Example Output:
    ```sequenceDiagram
    participant CT as Client
    participant SR as Server
    Note over CT: Sending a request
    CT->>SR: Request (Data: X)
    activate SR
    alt Successful Response
        SR-->>CT: Response (Data: Y)
    else Error Case
        SR-->>CT: Error (Invalid Data)
    end
    deactivate SR
    ```

    {task_description}
    """


class SyntheticDataGenerator:
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.environ.get('ANTHROPIC_API_KEY')
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable must be set")
        self.client = Anthropic(api_key=self.api_key)

    def load_seed_examples(self, yaml_path: str) -> List[Dict[str, Any]]:
        with open(yaml_path, 'r') as f:
            data = yaml.safe_load(f)
        return data['examples']

    def format_task_description(self, example: Dict[str, Any]) -> str:
        return example['nl_task_desc'].strip()

    def generate_mermaid_diagram(self, task_desc: str, max_retries: int = 3) -> str:
        # Use replace instead of format becvause of {} chars
        prompt = MERMAID_PROMPT_TEMPLATE.replace('{task_description}', task_desc)

        for attempt in range(max_retries):
            try:
                message = self.client.messages.create(
                    model="claude-sonnet-4-5",
                    max_tokens=4096,
                    messages=[{
                        "role": "user",
                        "content": prompt
                    }]
                )

                # Extract diagram from response
                response_text = message.content[0].text

                # Remove markdown code fences
                if "```sequenceDiagram" in response_text:
                    diagram = response_text.split("```sequenceDiagram")[1].split("```")[0].strip()
                    diagram = "```sequenceDiagram\n" + diagram + "\n```"
                elif "```mermaid" in response_text:
                    diagram = response_text.split("```mermaid")[1].split("```")[0].strip()
                    diagram = "```sequenceDiagram\n" + diagram + "\n```"
                elif "```" in response_text:
                    diagram = "```sequenceDiagram\n" + response_text.split("```")[1].strip() + "\n```"
                else:
                    diagram = "```sequenceDiagram\n" + response_text.strip() + "\n```"

                return diagram

            except Exception as e:
                print(f"  Attempt {attempt + 1} failed: {e}")
                if attempt == max_retries - 1:
                    raise

        return None

    def create_dataset_row(self, example: Dict[str, Any], diagram: str) -> Dict[str, str]:
        task_desc = self.format_task_description(example)
        full_prompt = MERMAID_PROMPT_TEMPLATE.replace('{task_description}', task_desc)

        return {
            'nl_task_title': example['nl_task_title'],
            'nl_task_desc': example['nl_task_desc'],
            'input_prompt': full_prompt,
            'expected_output': diagram,
            'category': example.get('category', 'general'),
            'complexity': example.get('complexity', 'medium'),
            'source': example.get('source', 'synthetic')
        }

    def generate_variations(self, seed_example: Dict[str, Any], num_variations: int = 2) -> List[Dict[str, Any]]:
        variations = []

        variation_prompt = f"""Based on this OpenRemote task description, generate {num_variations} similar but distinct task variations.
            Each variation should:
            - Keep the same general category ({seed_example.get('category', 'general')})
            - Change some components or interaction details
            - Add different error scenarios or edge cases
            - Maintain the same format structure

            Original task:
            Title: {seed_example['nl_task_title']}
            Description: {seed_example['nl_task_desc']}

            Generate {num_variations} variations as a JSON array with fields: nl_task_title, nl_task_desc, category, complexity.
            Return ONLY the JSON array, no other text."""

        try:
            message = self.client.messages.create(
                model="claude-sonnet-4-5-20250929",
                max_tokens=4096,
                messages=[{
                    "role": "user",
                    "content": variation_prompt
                }]
            )

            response_text = message.content[0].text.strip()

            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0].strip()
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0].strip()

            variations_data = json.loads(response_text)

            for var_data in variations_data:
                variation = {
                    'id': f"{seed_example['id']}_var_{len(variations)}",
                    'source': f"variation_of_{seed_example['id']}",
                    'nl_task_title': var_data['nl_task_title'],
                    'nl_task_desc': var_data['nl_task_desc'],
                    'category': var_data.get('category', seed_example.get('category')),
                    'complexity': var_data.get('complexity', seed_example.get('complexity'))
                }
                variations.append(variation)

        except Exception as e:
            print(f"  Failed to generate variations: {e}")

        return variations

    def generate_dataset(
        self,
        seed_yaml: str,
        output_csv: str,
        num_variations_per_seed: int = 2,
        generate_variations_flag: bool = True
    ):
        print(f"Loading seed examples from {seed_yaml}...")
        seed_examples = self.load_seed_examples(seed_yaml)
        print(f"Loaded {len(seed_examples)} seed examples")

        all_examples = []
        dataset_rows = []

        # Process seed examples
        for i, example in enumerate(seed_examples):
            print(f"\n[{i+1}/{len(seed_examples)}] Processing: {example['nl_task_title']}")
            all_examples.append(example)

            # Generate variations 
            if generate_variations_flag and num_variations_per_seed > 0:
                print(f"  Generating {num_variations_per_seed} variations...")
                variations = self.generate_variations(example, num_variations_per_seed)
                all_examples.extend(variations)
                print(f"  Generated {len(variations)} variations")

        # Generate diagrams 
        print(f"\n\nGenerating Mermaid diagrams for {len(all_examples)} examples...")
        for i, example in enumerate(all_examples):
            print(f"\n[{i+1}/{len(all_examples)}] Generating diagram: {example['nl_task_title']}")

            try:
                task_desc = self.format_task_description(example)
                diagram = self.generate_mermaid_diagram(task_desc)

                if diagram:
                    row = self.create_dataset_row(example, diagram)
                    dataset_rows.append(row)
                    print(f"  ✓ Success")
                else:
                    print(f"  ✗ Failed to generate diagram")

            except Exception as e:
                import traceback
                print(f"  ✗ Error: {e}")
                traceback.print_exc()
                continue

        # Save to CSV
        print(f"\n\nSaving {len(dataset_rows)} examples to {output_csv}...")
        with open(output_csv, 'w', newline='', encoding='utf-8') as f:
            if dataset_rows:
                writer = csv.DictWriter(f, fieldnames=dataset_rows[0].keys())
                writer.writeheader()
                writer.writerows(dataset_rows)

        print(f"✓ Dataset saved successfully!")
        print(f"\nSummary:")
        print(f"  Seed examples: {len(seed_examples)}")
        print(f"  Total examples generated: {len(all_examples)}")
        print(f"  Successfully created diagrams: {len(dataset_rows)}")
        print(f"  Output file: {output_csv}")


def main():
    parser = argparse.ArgumentParser(
        description='Generate MermaidJS sequence diagram dataset for OpenRemote'
    )
    parser.add_argument(
        '--seed-yaml',
        default='seed_examples.yaml',
        help='Path to seed examples YAML file'
    )
    parser.add_argument(
        '--output',
        default=f'synthetic_dataset_{datetime.now().strftime("%Y_%m_%d_%H_%M_%S")}.csv',
        help='Output CSV file path'
    )
    parser.add_argument(
        '--num-variations',
        type=int,
        default=2,
        help='Number of variations to generate per seed example'
    )
    parser.add_argument(
        '--no-variations',
        action='store_true',
        help='Disable variation generation (only use seed examples)'
    )
    parser.add_argument(
        '--api-key',
        help='Anthropic API key (or set ANTHROPIC_API_KEY env var)'
    )

    args = parser.parse_args()

    generator = SyntheticDataGenerator(api_key=args.api_key)
    generator.generate_dataset(
        seed_yaml=args.seed_yaml,
        output_csv=args.output,
        num_variations_per_seed=args.num_variations,
        generate_variations_flag=not args.no_variations
    )


if __name__ == '__main__':
    main()
