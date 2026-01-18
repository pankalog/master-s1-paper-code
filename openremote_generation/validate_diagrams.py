#!/usr/bin/env python3

import csv
import re
import argparse
from typing import List, Dict, Tuple
from collections import defaultdict


class MermaidValidator:

    def __init__(self):
        self.errors = []
        self.warnings = []

    def validate_diagram(self, diagram: str, title: str = "Unknown") -> Tuple[bool, List[str], List[str]]:
        
        self.errors = []
        self.warnings = []

        # Remove markdown code fences
        diagram = diagram.strip()
        if diagram.startswith("```"):
            lines = diagram.split("\n")
            diagram = "\n".join(lines[1:-1])

        lines = [line.strip() for line in diagram.split("\n") if line.strip()]

        # Check for sequenceDiagram declaration
        if not lines or not lines[0].startswith("sequenceDiagram"):
            self.errors.append("Missing 'sequenceDiagram' declaration")
            return False, self.errors, self.warnings

        # Extract participants
        participants = set()
        for line in lines:
            if line.startswith("participant "):
                match = re.match(r'participant\s+(\w+)(?:\s+as\s+(.+))?', line)
                if match:
                    participants.add(match.group(1))
                else:
                    self.errors.append(f"Invalid participant definition: {line}")

        if not participants:
            self.warnings.append("No participants explicitly defined")

        # Track activation state
        activation_stack = defaultdict(int)

        # Track alt/opt/loop blocks
        block_stack = []

        # Validate each line
        for i, line in enumerate(lines[1:], start=2):  # Skip sequenceDiagram line
            # Skip empty lines
            if not line or line.startswith("Note "):
                continue

            # Participant definitions
            if line.startswith("participant "):
                continue

            # Activation
            if line.startswith("activate "):
                actor = line.split()[1]
                activation_stack[actor] += 1
                continue

            # Deactivation
            if line.startswith("deactivate "):
                actor = line.split()[1]
                if activation_stack[actor] <= 0:
                    self.errors.append(f"Line {i}: Deactivate without activate for {actor}")
                else:
                    activation_stack[actor] -= 1
                continue

            # Alt/opt/loop/par blocks
            if line.startswith(("alt ", "opt ", "loop ", "par ")):
                block_stack.append(line.split()[0])
                continue

            if line == "else":
                if not block_stack or block_stack[-1] != "alt":
                    self.errors.append(f"Line {i}: 'else' without matching 'alt'")
                continue

            if line == "end":
                if not block_stack:
                    self.errors.append(f"Line {i}: 'end' without matching block start")
                else:
                    block_stack.pop()
                continue

            # Message/arrow patterns
            arrow_pattern = r'(.+?)(-->>|-->>?|->|-->|-->>|\->>)(.*)'
            if re.search(arrow_pattern, line):
                # Valid message line
                continue

            # If we get here, line doesn't match any known pattern
            if not line.startswith(("rect ", "autonumber", "box ")):
                self.warnings.append(f"Line {i}: Unrecognized syntax: {line[:50]}")

        # Check for unclosed blocks
        if block_stack:
            self.errors.append(f"Unclosed blocks: {', '.join(block_stack)}")

        # Check for unbalanced activations
        for actor, count in activation_stack.items():
            if count != 0:
                self.warnings.append(
                    f"Unbalanced activation for {actor}: "
                    f"{count} more activate than deactivate"
                )

        # Check for basic interaction patterns
        has_requests = any("->>" in line for line in lines)
        has_responses = any("-->>" in line for line in lines)

        if has_requests and not has_responses:
            self.warnings.append("Diagram has requests but no responses")

        is_valid = len(self.errors) == 0
        return is_valid, self.errors, self.warnings


def validate_dataset(csv_path: str, verbose: bool = False) -> Dict[str, int]:
    validator = MermaidValidator()
    stats = {
        'total': 0,
        'valid': 0,
        'invalid': 0,
        'with_warnings': 0
    }

    print(f"Validating diagrams in {csv_path}...\n")

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    for i, row in enumerate(rows, start=1):
        stats['total'] += 1
        title = row['nl_task_title']
        diagram = row['expected_output']

        is_valid, errors, warnings = validator.validate_diagram(diagram, title)

        if is_valid:
            stats['valid'] += 1
            if verbose:
                print(f"✓ [{i}/{len(rows)}] {title}")
        else:
            stats['invalid'] += 1
            print(f"✗ [{i}/{len(rows)}] {title}")
            for error in errors:
                print(f"  ERROR: {error}")

        if warnings:
            stats['with_warnings'] += 1
            if verbose or not is_valid:
                for warning in warnings:
                    print(f"  WARNING: {warning}")

        if verbose or not is_valid:
            print()

    print("\n" + "="*60)
    print("VALIDATION SUMMARY")
    print("="*60)
    print(f"Total diagrams:     {stats['total']}")
    print(f"Valid:              {stats['valid']} ({stats['valid']/stats['total']*100:.1f}%)")
    print(f"Invalid:            {stats['invalid']} ({stats['invalid']/stats['total']*100:.1f}%)")
    print(f"With warnings:      {stats['with_warnings']} ({stats['with_warnings']/stats['total']*100:.1f}%)")

    return stats


def main():
    parser = argparse.ArgumentParser(description='Validate Mermaid sequence diagrams in dataset')
    parser.add_argument(
        '--input',
        required=True,
        help='Input CSV file with generated diagrams'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Show all validation results, not just errors'
    )

    args = parser.parse_args()

    stats = validate_dataset(args.input, verbose=args.verbose)

    # Exit with error code if any invalid diagrams
    exit(0 if stats['invalid'] == 0 else 1)


if __name__ == '__main__':
    main()
