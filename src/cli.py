#!/usr/bin/env python3
"""
CLI for autogen-commit
"""
import argparse
import sys
from rich.console import Console
from rich.panel import Panel
from generator import CommitMessageGenerator


console = Console()


def main():
    parser = argparse.ArgumentParser(
        description="Generate commit messages using local LLM"
    )
    parser.add_argument(
        "--model",
        type=str,
        default="gpt-oss:20b",
        help="Ollama model name (default: gpt-oss:20b)"
    )
    parser.add_argument(
        "--repo",
        type=str,
        default=".",
        help="Repository path (default: current directory)"
    )
    parser.add_argument(
        "-i", "--interactive",
        action="store_true",
        help="Interactive mode"
    )
    parser.add_argument(
        "--instruction",
        type=str,
        help="Custom instruction for commit message generation"
    )

    args = parser.parse_args()

    try:
        # Initialize
        console.print(f"[cyan]Using model: {args.model}[/cyan]")
        generator = CommitMessageGenerator(model=args.model)

        # Get changes
        console.print("[cyan]Analyzing changes...[/cyan]")
        diff = generator.get_git_diff(args.repo)

        if not diff or diff == "No changes detected":
            console.print("[yellow]No changes detected[/yellow]")
            return 0

        # Generate
        console.print("[cyan]Generating message...[/cyan]")
        message = generator.generate(diff, args.repo, args.instruction)

        # Display
        console.print()
        console.print(Panel(
            message,
            title="Generated Commit Message",
            border_style="green"
        ))

        if args.interactive:
            console.print("\n[bold]Options:[/bold]")
            console.print("  1) Accept")
            console.print("  2) Regenerate")
            console.print("  3) Cancel")

            choice = input("\nChoice [1-3]: ").strip()

            if choice == "1":
                console.print(f"\n[green]✓[/green] {message}")
            elif choice == "2":
                # Ask for custom instruction
                custom = input("\nCustom instruction (press Enter to skip): ").strip()
                console.print("[cyan]Regenerating...[/cyan]")
                message = generator.generate(diff, args.repo, custom or None)
                console.print(Panel(message, border_style="green"))
            else:
                console.print("[yellow]Cancelled[/yellow]")

        return 0

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        return 1


if __name__ == "__main__":
    sys.exit(main())