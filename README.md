# Cost-of-Error Evaluation Framework Implementation

Proof-of-concept implementation for evaluating AI-generated MermaidJS sequence diagram DSL code using a generic LLM-as-a-Judge approach with each judge being used as a domain expert. Inspired by `https://github.com/IBM/MermaidSeqBench-Eval`.

## What It Does

1. Takes natural language prompts from a dataset (dataset generation pipeline found in `openremote_generation/`)
2. Sends them to an LLM to generate MermaidJS sequence diagrams with the required context
3. Evaluates the output from the LLM under Test using multiple domain expert judges
4. Produces scored evaluations and test reports with the cost-of-error estimates

## Installation

```bash
pip install -r requirements.txt
```

## Environment Variables

Create a `.env` file:

```bash
OPENAI_API_KEY=your_openai_api_key
ANTHROPIC_API_KEY=your_anthropic_api_key
```

## Usage

```bash
python3 eval.py \
  --dataset openremote \
  --model gpt-5-mini \
  --model_api_endpoint https://api.openai.com/v1 \
  --judge claude-sonnet-4-5 \
  --judge_api_endpoint https://api.anthropic.com
```

## Customization

To customize all prompts and architecture, refer to `judge-criteria.yaml` and `utils.py`. 

### Arguments

| Argument | Description |
|----------|-------------|
| `--dataset` | `mermaidseqbench` dataset (from HuggingFace) or `openremote` (local CSV) |
| `--model` | Model to evaluate (e.g., `gpt-4o`, `gpt-5-mini`) |
| `--model_api_endpoint` | API endpoint for the model |
| `--judge` | Judge model for evaluation (e.g., `claude-sonnet-4-5`) |
| `--judge_api_endpoint` | API endpoint for the judge |
| `--output` | Output folder (default: `./`) |
| `--crit_file` | Criteria config file (default: `judge-criteria.yaml`) |

## Output

- `results__YYYY_MM_DD.HH_MM_SS.csv` - Evaluation results with scores and test reports
- `log_hostname__timestamp.log` - Execution logs

## Attribution

Inspired by `https://github.com/IBM/MermaidSeqBench-Eval`.