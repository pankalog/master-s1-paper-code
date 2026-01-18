# OpenRemote Synthetic Data Generation Pipeline

This pipeline generates synthetic training data for LLM-to-MermaidJS sequence diagram generation tasks, focused on OpenRemote platform integration and feature implementation scenarios. Used in my Research Paper for the Cost-of-Error Evaluation Framework Implementation.

## Overview

1. **Seed Examples**: Manually crafted examples based on real OpenRemote GitHub issues and feature requests
2. **LLM Generation**: Automated expansion using large language models
3. **Validation**: Syntax checking and semantic verification

## Data Structure

Each dataset contains as columns:
- `nl_task_title`: Short descriptive title (20-68 chars)
- `nl_task_desc`: Detailed natural language description of the feature/integration (346-1.6k chars)
- `input_prompt`: Full instructional prompt with guidelines and examples
- `expected_output`: Syntactically correct Mermaid sequence diagram code

## OpenRemote Context

The generated tasks focus around:
- **Feature Integration**: Adding new capabilities to the OpenRemote platform
- **API Interactions**: Asset management, authentication, data processing
- **System Architecture**: Service communication, authentication flows, data persistence
- **Real-world Scenarios**: Based on actual GitHub issues and OpenAPI specifications

## Data Sources

- **OpenRemote OpenAPI Spec**: [staging.demo.openremote.app/api/master/openapi.json](https://staging.demo.openremote.app/api/master/openapi.json)
- **GitHub Issues**: Real feature requests from [github.com/openremote/openremote](https://github.com/openremote/openremote)
- **MermaidSeqBench**: Reference dataset for format and quality standards

## Usage

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Generate Synthetic Data
```bash
python generate_synthetic.py --num-examples 100 --output synthetic_dataset.csv
```

### 3. Validate Generated Diagrams
```bash
python validate_diagrams.py --input synthetic_dataset.csv
```