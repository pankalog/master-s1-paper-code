#!/usr/bin/env python3

import os
import requests
import yaml
import argparse
from typing import List, Dict, Any
from datetime import datetime

class GitHubIssueMiner:
    def __init__(self, repo: str = "openremote/openremote", github_token: str = None):
        self.repo = repo
        self.base_url = f"https://api.github.com/repos/{repo}"
        self.headers = {
            "Accept": "application/vnd.github.v3+json"
        }
        if github_token:
            self.headers["Authorization"] = f"token {github_token}"

    def fetch_issues(
        self,
        labels: List[str] = None,
        state: str = "all",
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        
        params = {
            "state": state,
            "per_page": min(limit, 100),
            "sort": "created",
            "direction": "desc"
        }

        if labels:
            params["labels"] = ",".join(labels)

        try:
            response = requests.get(
                f"{self.base_url}/issues",
                headers=self.headers,
                params=params
            )
            response.raise_for_status()
            issues = response.json()

            # Filter out pull requests (they appear in issues endpoint)
            issues = [issue for issue in issues if "pull_request" not in issue]

            return issues[:limit]

        except Exception as e:
            print(f"Error fetching issues: {e}")
            return []

    def classify_category(self, issue: Dict[str, Any]) -> str:
        title = issue.get("title", "").lower()
        body = issue.get("body", "").lower()
        labels = [label["name"].lower() for label in issue.get("labels", [])]

        # Category keywords
        categories = {
            "authentication": ["auth", "login", "oauth", "mtls", "certificate", "security"],
            "asset-management": ["asset", "device", "sensor", "thing"],
            "alarm-management": ["alarm", "alert", "notification"],
            "data-analytics": ["data", "analytics", "query", "time-series", "chart"],
            "automation": ["rule", "automation", "trigger", "flow"],
            "gateway-multi-tenancy": ["gateway", "realm", "tenant", "multi-tenant"],
            "user-management": ["user", "role", "permission", "access"],
            "notifications": ["notification", "email", "push", "sms"],
            "iot-provisioning": ["provisioning", "mqtt", "iot", "device registration"]
        }

        # Check title and body for keywords
        for category, keywords in categories.items():
            if any(keyword in title or keyword in body for keyword in keywords):
                return category

        # Check labels
        for category, keywords in categories.items():
            if any(keyword in label for label in labels for keyword in keywords):
                return category

        return "general"

    def estimate_complexity(self, issue: Dict[str, Any]) -> str:
        body = issue.get("body", "") or ""
        comments = issue.get("comments", 0)
        labels = [label["name"].lower() for label in issue.get("labels", [])]

        # High complexity indicators
        if any(label in labels for label in ["major", "breaking-change", "architecture"]):
            return "high"
        if comments > 10 or len(body) > 2000:
            return "high"

        # Low complexity indicators
        if any(label in labels for label in ["minor", "trivial", "documentation"]):
            return "low"
        if comments < 3 and len(body) < 500:
            return "low"

        return "medium"

    def convert_to_seed_example(self, issue: Dict[str, Any]) -> Dict[str, Any]:
        title = issue.get("title", "Unknown")
        body = issue.get("body", "") or ""
        issue_number = issue.get("number", 0)
        issue_url = issue.get("html_url", "")

        # Extract purpose from title
        purpose = title

        # Try to identify main components from body
        components = []
        if "backend" in body.lower():
            components.append("Backend for Frontend (BFF)")
        if "frontend" in body.lower() or "ui" in body.lower():
            components.append("Web Dashboard")
        if "mobile" in body.lower():
            components.append("Mobile App")
        if "database" in body.lower() or "db" in body.lower():
            components.append("Database")
        if "mqtt" in body.lower():
            components.append("MQTT Broker")
        if not components:
            components = ["User", "Frontend", "Backend", "Database"]

        # Build task description
        task_desc = f"""Purpose: {purpose}
            Main Components: {', '.join(components)}
            Interactions:
            1. User Action: User initiates the {purpose.lower()} process
            2. System Processing: System validates and processes the request
            3. Data Storage: Changes are persisted to the database
            4. Response: User receives confirmation or error message

            Note: This is a template generated from GitHub issue #{issue_number}.
            Full description: {body[:500]}...

            Error Handling:
            - Validation failures return appropriate error messages
            - System errors are logged and user is notified
            """

        seed_example = {
            'id': f"github_issue_{issue_number}",
            'source': issue_url,
            'nl_task_title': title,
            'nl_task_desc': task_desc,
            'category': self.classify_category(issue),
            'complexity': self.estimate_complexity(issue),
            'original_issue': {
                'number': issue_number,
                'state': issue.get('state'),
                'created_at': issue.get('created_at'),
                'labels': [label['name'] for label in issue.get('labels', [])]
            }
        }

        return seed_example

    def mine_issues(
        self,
        output_file: str,
        labels: List[str] = None,
        limit: int = 10
    ):
        print(f"Fetching up to {limit} issues from {self.repo}...")

        if labels:
            print(f"Filtering by labels: {', '.join(labels)}")

        issues = self.fetch_issues(labels=labels, limit=limit)

        print(f"Fetched {len(issues)} issues")

        seed_examples = []
        for i, issue in enumerate(issues, start=1):
            print(f"[{i}/{len(issues)}] Processing issue #{issue['number']}: {issue['title'][:60]}...")
            seed_example = self.convert_to_seed_example(issue)
            seed_examples.append(seed_example)

        # Save to YAML
        output = {
            'metadata': {
                'source': 'github_issue_miner',
                'repository': self.repo,
                'generated_at': datetime.now().isoformat(),
                'total_examples': len(seed_examples),
                'labels': labels
            },
            'examples': seed_examples
        }

        with open(output_file, 'w') as f:
            yaml.dump(output, f, default_flow_style=False, sort_keys=False)

        print(f"\n Saved {len(seed_examples)} seed examples to {output_file}")

        # Print summary
        categories = {}
        for example in seed_examples:
            cat = example['category']
            categories[cat] = categories.get(cat, 0) + 1

        print("\nCategory distribution:")
        for category, count in sorted(categories.items(), key=lambda x: x[1], reverse=True):
            print(f"  {category}: {count}")


def main():
    parser = argparse.ArgumentParser(
        description='Mine GitHub issues for seed examples'
    )
    parser.add_argument(
        '--repo',
        default='openremote/openremote',
        help='GitHub repository (owner/repo)'
    )
    parser.add_argument(
        '--labels',
        nargs='+',
        default=['enhancement', 'feature'],
        help='Filter by labels'
    )
    parser.add_argument(
        '--limit',
        type=int,
        default=10,
        help='Maximum number of issues to fetch'
    )
    parser.add_argument(
        '--output',
        default='mined_seeds.yaml',
        help='Output YAML file'
    )
    parser.add_argument(
        '--github-token',
        help='GitHub personal access token (or set GITHUB_TOKEN env var)'
    )

    args = parser.parse_args()

    github_token = args.github_token or os.environ.get('GITHUB_TOKEN')

    miner = GitHubIssueMiner(repo=args.repo, github_token=github_token)
    miner.mine_issues(
        output_file=args.output,
        labels=args.labels,
        limit=args.limit
    )


if __name__ == '__main__':
    main()
