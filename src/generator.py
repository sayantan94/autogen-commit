import requests
from typing import Optional
from git_analyzer import GitAnalyzer

class CommitMessageGenerator:
    SYSTEM_PROMPT = """You are analyzing git changes and must write a commit message based ONLY on the actual file changes shown.

READ THE GIT CHANGES CAREFULLY and describe what was actually modified, not what you think might be there.

FORMAT:
Line 1: type(scope): brief summary (max 72 chars)
Line 2: blank
Lines 3-7: Detailed description of the actual changes

TYPES: feat|fix|refactor|docs|test|chore|perf

OUTPUT RULES:
- NO markdown, NO code blocks (no ```)
- NO meta-commentary
- Describe ONLY what you see in the git changes below
- Do NOT invent features that aren't in the changes

CORRECT EXAMPLE:
chore: add initial project configuration

Add .gitignore with Python, IDE, and OS exclusions.
Create README with project setup instructions and usage examples.
Add requirements.txt with core dependencies."""

    def __init__(
            self,
            model: str = "gpt-oss:20b",
            ollama_url: str = "http://localhost:11434"
    ):
        """
        Initialize generator

        Args:
            model: Ollama model name (e.g., 'mistral', 'llama2', 'codellama')
            ollama_url: Ollama API URL

        Raises:
            ConnectionError: If Ollama is not running
        """
        self.model = model
        self.ollama_url = ollama_url
        self._check_ollama()

    def _check_ollama(self) -> None:
        """
        Check if Ollama is running and model is available

        Raises:
            ConnectionError: If Ollama is not accessible
        """
        try:
            response = requests.get(
                f"{self.ollama_url}/api/tags",
                timeout=5
            )
            if response.status_code == 200:
                models = [m["name"] for m in response.json().get("models", [])]
                if self.model not in models and not any(self.model in m for m in models):
                    print(f"Warning: Model '{self.model}' not found. Available: {models}")
                    print(f"Run: ollama pull {self.model}")
        except requests.exceptions.ConnectionError as e:
            raise ConnectionError(
                "Cannot connect to Ollama. Make sure it's running:\n"
                "  1. Install: brew install ollama\n"
                "  2. Start: ollama serve\n"
                "  3. Pull model: ollama pull mistral"
            ) from e
        except requests.exceptions.Timeout:
            raise ConnectionError("Ollama connection timeout")
        except (requests.exceptions.RequestException, ValueError) as e:
            raise ConnectionError(f"Error checking Ollama: {str(e)}") from e

    def get_git_diff(self, repo_path: str = ".") -> str:
        """
        Get git diff using GitAnalyzer

        Args:
            repo_path: Path to git repository

        Returns:
            Formatted git diff string

        Raises:
            ValueError: If repo_path is not a valid git repository
        """
        try:
            analyzer = GitAnalyzer(repo_path)
            return analyzer.get_commit_context()
        except ValueError as e:
            raise ValueError(f"Git repository error: {str(e)}") from e

    def _build_prompt(self, diff: str, custom_instruction: Optional[str] = None) -> str:
        """
        Build detailed prompt for LLM with context

        Args:
            diff: Git diff content
            custom_instruction: Additional custom instructions from user

        Returns:
            Formatted prompt for LLM
        """
        # Analyze the diff to provide context
        is_initial_commit = "Files Changed ===" in diff and len(diff.split('\n')) > 10

        # Add context hint for initial commits
        context_hint = ""
        if is_initial_commit:
            context_hint = "\nNOTE: This appears to be an initial project setup. Focus on describing what configuration files, documentation, and project structure are being added."

        # Add custom instructions if provided
        custom_hint = ""
        if custom_instruction:
            custom_hint = f"\n\nADDITIONAL INSTRUCTIONS: {custom_instruction}"

        return f"""{self.SYSTEM_PROMPT}
{context_hint}{custom_hint}

=== GIT CHANGES TO ANALYZE ===
{diff}

Based ONLY on the git changes shown above, write the commit message now:"""

    def generate(
            self,
            diff: Optional[str] = None,
            repo_path: str = ".",
            custom_instruction: Optional[str] = None
    ) -> str:
        """
        Generate detailed commit message

        Args:
            diff: Git diff (auto-detected if None)
            repo_path: Repository path
            custom_instruction: Additional custom instructions for the LLM

        Returns:
            Generated commit message
        """
        # Get diff if not provided
        if diff is None:
            try:
                diff = self.get_git_diff(repo_path)
            except ValueError as e:
                return f"Error: {str(e)}"

        # Check for changes
        if not diff or diff == "No changes detected":
            return "No changes to commit"

        # Check if diff is too short to be meaningful
        if len(diff.strip()) < 10:
            return "No meaningful changes to commit"

        prompt = self._build_prompt(diff, custom_instruction)

        try:
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "system": "You write git commit messages. Output only raw text commit messages without any markdown, code blocks, or formatting.",
                    "stream": False,
                    "options": {
                        "temperature": 0.5,  # Lower for better instruction following
                        "top_p": 0.9,
                        "top_k": 40,
                        "num_predict": 200,
                        "repeat_penalty": 1.1,
                    }
                },
                timeout=300
            )

            if response.status_code == 200:
                message = response.json().get("response", "").strip()

                if not message:
                    return "Unable to generate commit message"

                return message
            else:
                return f"Error: HTTP {response.status_code}"

        except requests.exceptions.Timeout:
            return "Error: Request timeout (Ollama not responding)"
        except requests.exceptions.ConnectionError:
            return "Error: Cannot connect to Ollama"
        except (requests.exceptions.RequestException, ValueError) as e:
            return f"Error: {str(e)}"



    def get_file_summary(self, repo_path: str = ".") -> str:
        """
        Get a summary of files being changed (useful for debugging)

        Args:
            repo_path: Repository path

        Returns:
            Summary of changes
        """
        try:
            analyzer = GitAnalyzer(repo_path)
            changes = analyzer.get_all_changes()

            summary = []
            if changes["staged"]["files"]:
                summary.append(f"Staged: {len(changes['staged']['files'])} files")


            return "\n".join(summary)
        except Exception as e:
            return f"Error: {str(e)}"


def generate_commit_message(
        repo_path: str = ".",
        model: str = "gpt-oss:20b",
        verbose: bool = False
) -> str:
    """
    Simple function to generate detailed commit message

    Args:
        repo_path: Git repository path
        model: Ollama model name
        verbose: Print debug information

    Returns:
        Commit message


    """
    try:
        generator = CommitMessageGenerator(model=model)

        if verbose:
            print("Files to commit:")
            print(generator.get_file_summary(repo_path))
            print()


        return generator.generate(repo_path=repo_path)
    except ConnectionError as e:
        return f"Error: {str(e)}"