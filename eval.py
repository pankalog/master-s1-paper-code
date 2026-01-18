import pandas as pd
import argparse

import requests
import yaml
from datasets import load_dataset, Dataset
from openai import OpenAI
from utils import *
from http.client import HTTPConnection
from anthropic import Anthropic


log = get_logger(__name__)


# -------- LLM helper --------


def _sanitize_anthropic_base_url(endpoint):
    if not endpoint:
        return "https://api.anthropic.com"
    sanitized = endpoint.rstrip("/")
    for suffix in ("/v1/messages", "/v1"):
        if sanitized.endswith(suffix):
            sanitized = sanitized[: -len(suffix)]
    return sanitized or "https://api.anthropic.com"


def request_completion(client, provider, model, user_prompt, max_tokens, system_prompt=None):
    """Generic completion request that works with both OpenAI and Anthropic."""
    if provider == "anthropic":
        kwargs = {
            "model": model,
            "max_tokens": max_tokens or DEFAULT_MAX_NEW_TOKENS_MODEL,
            "messages": [{"role": "user", "content": str(user_prompt)}],
        }
        if system_prompt:
            kwargs["system"] = str(system_prompt)
        response = client.messages.create(**kwargs)
        content_blocks = getattr(response, "content", [])
        texts = []
        for block in content_blocks:
            if hasattr(block, "text") and block.text:
                texts.append(block.text)
            elif isinstance(block, dict) and block.get("type") == "text":
                texts.append(block.get("text", ""))
        return "\n".join(texts).strip()

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": str(system_prompt)})
    messages.append({"role": "user", "content": str(user_prompt)})
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        max_completion_tokens=max_tokens,
    )
    return response.choices[0].message.content


def request_judge_completion(judge_client, judge_provider, judge_model, system_prompt, user_prompt, max_tokens):
    return request_completion(judge_client, judge_provider, judge_model, user_prompt, max_tokens, system_prompt)


def evaluate(judge_client, judge_model, prompt_template, agent_prompt, agent_response, expected_agent_response, judge_provider):
    global log
    
    context = {
        "agent_prompt": agent_prompt,
        "agent_response": agent_response,
        "expected_agent_response": expected_agent_response
    }
    rendered_prompt = render_prompt(prompt_template, context)
    log.debug(f'[evaluate] rendered_prompt: {rendered_prompt}')
    chat_response = request_judge_completion(
        judge_client=judge_client,
        judge_provider=judge_provider,
        judge_model=judge_model,
        system_prompt=JUDGE_SYS_PROMPT,
        user_prompt=rendered_prompt,
        max_tokens=DEFAULT_MAX_NEW_TOKENS_JUDGE,
    )
    log.debug(f"[evaluate] Response from API: {chat_response}")
    return chat_response


# -------- main --------------


def main(args):
    global log

    os.makedirs(args.output, exist_ok=True)
    init_logger(args.output)

    # Load dataset based on the --dataset argument
    if args.dataset == "openremote":
        log.info("Loading OpenRemote dataset from CSV...")
        df = pd.read_csv("openremote_generation/test_with_variations.csv")
    else:  # default to mermaidseqbench
        log.info("Loading MermaidSeqBench dataset from Hugging Face...")
        mermseqbench_ds = load_dataset("ibm-research/MermaidSeqBench")
        df = mermseqbench_ds["train"].to_pandas()

    log.info(f'Loaded data with {len(df)} rows:\n"{df.head()}"...')

    with open(args.crit_file, 'r') as file:
        crit_config = yaml.safe_load(file)
    log.info(f"Loaded LLMaJ criteria ({len(crit_config['judge_evaluation_criteria'])} in total)")

    seq_diagram_definition = requests.get(
        "https://github.com/mermaid-js/mermaid/raw/refs/heads/develop/packages/mermaid/src/diagrams/sequence/parser/sequenceDiagram.jison").text
    seq_diagram_definition = f"MermaidJS Sequence Diagram DSL definition:\n{seq_diagram_definition}"


    if args.dataset == "openremote":
        prompt = crit_config.get('openremote_introduction_prompt', [])

        openremote_suffix = "\n\n"+prompt

        openremote_docs_text = requests.get(
            "https://raw.githubusercontent.com/openremote/documentation/refs/heads/main/docs/user-guide/assets-agents-and-attributes.md",
            timeout=30,
        ).text
        
        openremote_openapi_text = ""

        # Load OpenAPI minispec
        with open("minispec.yaml", "r", encoding="utf-8") as f:
            openremote_openapi_text = f.read()

        if openremote_openapi_text == "":
            raise Error("Couldn't load OpenAPI text")

        openremote_suffix = f"{openremote_suffix}\n\n{openremote_docs_text}\n\n{openremote_openapi_text}"

        df[LLM_PROMPT_COL] = df[LLM_PROMPT_COL].fillna("").apply(
            lambda p: p if openremote_suffix in p else f"{p}{openremote_suffix}"
        )
        #df = df.iloc[[14]].copy()

    # expand the df with the ownership models
    ownership_models = crit_config.get('ownership_models', [])
    if ownership_models:
        new_rows = []
        for _, row in df.iterrows():
            original_prompt = row.get(LLM_PROMPT_COL)
            for model_owner in ownership_models:
                new_row = row.copy()
                new_prompt = f"\n{original_prompt}\n\n{model_owner['prompt_template']}"
                new_row[LLM_PROMPT_COL] = new_prompt
                new_rows.append(new_row)
        df = pd.DataFrame(new_rows)
        log.info(f"Expanded DataFrame with {len(ownership_models)} ownership models, new size: {len(df)}")


    # df.drop(df.index[2:], inplace=True)
    # df = df.iloc[:1]

# -----------------------------------    
#          LLM under Test
# -----------------------------------    
    model = args.model
    endpoint = args.model_api_endpoint or ""
    model_provider = "anthropic" if ("anthropic" in endpoint.lower() or "claude" in model.lower()) else "openai"

    if model_provider == "anthropic":
        if Anthropic is None:
            raise ImportError("anthropic package is required to run Anthropic models")
        sanitized_endpoint = _sanitize_anthropic_base_url(endpoint)
        client = Anthropic(
            api_key=ANTHROPIC_API_KEY,
            base_url=sanitized_endpoint,
        )
    else:
        client = OpenAI(
            base_url=endpoint,
            api_key=OPENAI_API_KEY,
        )
    log.info(f'Running LLM: {model} ({model_provider})')

    exhaustive_details_suffix = crit_config.get("exhaustive_details").strip()

    df[LLM_PROMPT_COL] = df[LLM_PROMPT_COL].fillna("").apply(
        lambda p: p if exhaustive_details_suffix in p else f"{p}\n\n{exhaustive_details_suffix}"
    )

    for i, row in tqdm(df.iterrows(), total=len(df), desc="model chat completions"):
        user_prompt = row.get(LLM_PROMPT_COL)
        user_prompt = f"{user_prompt}\n\nMermaidJS Sequence Diagram DSL definition:\n{seq_diagram_definition}"
        log.debug(f"[model] user_prompt: {user_prompt}")
        try:
            chat_response = request_completion(
                client=client,
                provider=model_provider,
                model=model,
                user_prompt=user_prompt,
                max_tokens=DEFAULT_MAX_NEW_TOKENS_MODEL,
            )
            log.debug(f"[model] Response from API: {chat_response}")
            df.at[i, LLM_OUTPUT_COL] = chat_response
        except Exception as e:
            log.debug(f"[model] Error from API: {e}")
            if hasattr(e, 'response') and e.response is not None:
                log.debug(f"[model] Full response body: {e.response.text}")
            else:
                log.debug("[model] No response body available")
            df.at[i, LLM_OUTPUT_COL] = ''

# -----------------------------------    
#                LLMaJ
# -----------------------------------    
    judge_model = args.judge
    judge_endpoint = args.judge_api_endpoint or ""
    judge_provider = "anthropic" if ("anthropic" in judge_endpoint.lower() or "claude" in judge_model.lower()) else "openai"

    if judge_provider == "anthropic":
        if Anthropic is None:
            raise ImportError("anthropic package is required to run Claude judges")
        sanitized_endpoint = _sanitize_anthropic_base_url(judge_endpoint)
        judge_client = Anthropic(
            api_key=ANTHROPIC_API_KEY,
            base_url=sanitized_endpoint,
        )
    else:
        judge_client = OpenAI(
            base_url=judge_endpoint,
            api_key=ANTHROPIC_API_KEY,
        )

    log.info(f'Running LLM: {judge_model} ({judge_provider})')
    for criterion in tqdm(crit_config['judge_evaluation_criteria'], desc="evaluating criteria"):
        log.info(f"Running criteria: {criterion['name']}")
        for i, row in tqdm(df.iterrows(), total=len(df), desc="judge chat completions"):
            judge_response = evaluate(
                judge_client=judge_client,
                judge_model=judge_model,
                prompt_template=criterion["prompt_template"],
                agent_prompt=row.get(LLM_PROMPT_COL),
                agent_response=row.get(LLM_OUTPUT_COL),
                expected_agent_response=row.get(EXPECTED_OUTPUT_COL),
                judge_provider=judge_provider)
            df.at[i, f"llm_judge_{criterion['name']}_response"] = judge_response
            df.at[i, f"score_{criterion['name']}"] = extract_float_from_string(judge_response)

# -----------------------------------    
#       Test Report Generation
# -----------------------------------    
    log.info("Generating test reports...")
    test_report_prompt_template = crit_config.get('test_report_prompt', {}).get('prompt_template')

    if test_report_prompt_template:
        for i, row in tqdm(df.iterrows(), total=len(df), desc="generating test reports"):
            # Construct the input for the test report prompt
            judge_responses_text = "\n"
            for criterion in crit_config['judge_evaluation_criteria']:
                name = criterion['name']
                response_col = f"llm_judge_{name}_response"
                score_col = f"score_{name}"
                judge_responses_text += f"{name.upper()}: {row.get(response_col, 'N/A')}\n"
                judge_responses_text += f"SCORE_{name.upper()}: {row.get(score_col, 'N/A')}\n"

            # Create the full prompt for the test report
            report_prompt = f"""NL_TASK_TITLE: {row.get('nl_task_title', 'N/A')}
            TASK_DESCRIPTION: {row.get('task_description', 'N/A')}
            INPUT_PROMPT: {row.get(LLM_PROMPT_COL, 'N/A')}
            LLM_OUTPUT: {row.get(LLM_OUTPUT_COL, 'N/A')}
            JUDGE_RESPONSES:{judge_responses_text}
            EXPECTED_OUTPUT: {row.get(EXPECTED_OUTPUT_COL, 'N/A')}
            """

            full_prompt = test_report_prompt_template + "\n" + report_prompt

            try:
                report_response = request_judge_completion(
                    judge_client=judge_client,
                    judge_provider=judge_provider,
                    judge_model=judge_model,
                    system_prompt="You are a helpful assistant that generates test reports.",
                    user_prompt=full_prompt,
                    max_tokens=DEFAULT_MAX_NEW_TOKENS_JUDGE,
                )
                df.at[i, 'test_report'] = report_response
            except Exception as e:
                log.error(f"Error generating test report for row {i}: {e}")
                df.at[i, 'test_report'] = "Error generating report."


# -----------------------------------    
#              Results
# -----------------------------------    
    score_columns = [col for col in df.columns if 'score_' in col]
    averages = df[score_columns].mean(skipna=True)

    log.info(f'Model: {model}\nJudge: {judge_model}\n\nMean scores over {len(df)} samples:\n{averages}\n')

    timestamp = datetime.now().strftime("%Y_%m_%d.%H_%M_%S")
    output_path = os.path.join(args.output, f'results__{timestamp}.csv')
    df.to_csv(output_path, index=False)
    log.info(f"Saved results to {output_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate an LLM on the specified dataset using LLMaJ with the RESTful OpenAI client.")
    parser.add_argument("--dataset",
                        default="mermaidseqbench",
                        choices=["mermaidseqbench", "openremote"],
                        help="Choose dataset to evaluate: 'mermaidseqbench' (from HuggingFace) or 'openremote' (from CSV). Default: mermaidseqbench")
    parser.add_argument("--model", required=True, help="Name or identifier of the model to evaluate.")
    parser.add_argument("--model_api_endpoint", required=True, help="REST API endpoint for the model (e.g., OpenAI-compatible endpoint URL).")
    parser.add_argument("--judge", required=True, help="Name or identifier of the judging model.")
    parser.add_argument("--judge_api_endpoint", required=True, help="REST API endpoint for the judging model (LLMaJ).")
    parser.add_argument("--output", default="./", help="Output folder for the evaluation results and log file (default: current directory).")
    parser.add_argument("--crit_file", default="judge-criteria.yaml", help="Path to the YAML file defining judgment criteria (default: judge-criteria.yaml).")
    args = parser.parse_args()
    main(args)