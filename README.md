# Autogen Commit

Generate git commit messages using local LLMs via Ollama.

## Prerequisites

Install Ollama:
```bash
brew install ollama
ollama serve
ollama pull mistral
```

## Installation

```bash
pip install autogen-commit
```

## Quick Start

```bash
# Generate commit message
autogen-commit

# Use different model
autogen-commit --model llama2

# Interactive mode
autogen-commit -i
```

## Python API

```python
from autogen_commit import generate_commit_message

message = generate_commit_message()
print(message)
# Output: feat: add user authentication
```

## Available Models

Any Ollama model works:
- `mistral` (default, recommended)
- `llama2`
- `codellama`
- `phi`

Pull models: `ollama pull <model-name>`

## How It Works

1. Uses `GitAnalyzer` to extract staged/unstaged changes
2. Sends clean prompt to Ollama
3. Returns conventional commit message

## Requirements

- Python 3.8+
- Ollama running locally
- Git repository

## License

MIT