"""
Autogen Commit - AI-powered commit message generator using local LLMs
"""

__version__ = "0.1.0"
__author__ = "Sayantan"
__description__ = "Generate commit messages using local LLMs with GGUF models"

from generator import generate_commit_message, CommitMessageGenerator
from git_analyzer import GitAnalyzer

__all__ = ["generate_commit_message", "CommitMessageGenerator", "GitAnalyzer"]