import os
import re
import socket
import random
import logging
from datetime import datetime
from tqdm import tqdm
from dotenv import load_dotenv
import warnings


warnings.filterwarnings("ignore")
load_dotenv()
tqdm.pandas()
SEED = 1337
random.seed(SEED)
OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", OPENAI_API_KEY)
LLM_PROMPT_COL = "input_prompt"
LLM_OUTPUT_COL = "llm_response"
EXPECTED_OUTPUT_COL = "expected_output"
DEFAULT_MAX_NEW_TOKENS_MODEL = 128000
DEFAULT_MAX_NEW_TOKENS_JUDGE = 128000
JUDGE_SYS_PROMPT = """You are an objective evaluator responsible for assessing MermaidJS 
sequence diagrams based on a given natural language specification as well as judging the quality of the software architecture proposed.
"""
JUDGE_SCORING_GUIDELINE = '''
---
Provide a numerical score (0.000 to 1.000) and a concise explanation.
Format the output as: <score>add_your_score_here</score>; <explanation>

Scoring scale:
- 0.90 to 1.00: Excellent
- 0.75 to 0.89: Minor issues
- 0.50 to 0.74: Moderate issues
- 0.25 to 0.49: Serious flaws
- 0.00 to 0.24: Critical failure
'''


# ----------- logging -----------


def init_logger(output_folder):
    hostname = socket.gethostname()
    timestamp = datetime.now().strftime("%Y_%m_%d.%H_%M_%S")
    log_path = os.path.join(output_folder, f'log_{hostname}__{timestamp}.log')
    
    logging.basicConfig(filename=log_path,
                        filemode='w',
                        level=logging.DEBUG, # .INFO
                        format='%(asctime)s %(name)-12s %(levelname)-8s %(message)s',
                        datefmt='%m-%d %H:%M')
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    logging.getLogger().addHandler(console)


def get_logger(name):
    return logging.getLogger(name)


# ----------- helpers -----------


def extract_float_from_string(s):
    if not s:
        return None
    match = re.search(
        r"<score>\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+))\s*</score>",
        s,
        flags=re.IGNORECASE,
    )
    return float(match.group(1)) if match else None


def render_prompt(template, context):
    if context.get("agent_response", "") == "":
        raise Error("failed to get agent_response?");
    full_template = template.strip() + "\n" + JUDGE_SCORING_GUIDELINE
    return full_template.format(
        agent_prompt=context.get("agent_prompt", ""),
        agent_response=context.get("agent_response", ""),
        expected_agent_response=context.get("expected_agent_response", "")
    )