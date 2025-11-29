import git
from typing import Dict, List, Optional, Any
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed


class GitAnalyzer:

    def __init__(self, repo_path: Optional[str] = None):
        """
        Initialize Git analyzer

        Args:
            repo_path: Path to git repository. If None, uses current directory

        Raises:
            ValueError: If path is not a valid git repository
        """
        self.repo_path = repo_path or "."
        #print(self.repo_path)
        try:
            self.repo = git.Repo(self.repo_path, search_parent_directories=True)
            #print(self.repo)
        except git.InvalidGitRepositoryError as e:
            raise ValueError(f"Not a git repository: {self.repo_path}") from e

    def get_staged_changes(self) -> Dict[str, Any]:
        """
        Get staged changes with parallel file processing

        Returns:
            Dictionary containing staged files with detailed diffs
        """
        # Use fast parallel method for all cases
        return self._get_staged_changes_parallel()

    def _get_staged_changes_parallel(self) -> Dict[str, Any]:
        """
        Parallel file processing with detailed diff extraction

        Returns:
            Dictionary with file-by-file analysis
        """
        changes = {
            "files": [],
            "stats": {"additions": 0, "deletions": 0, "files_changed": 0},
            "diff": ""
        }

        try:
            # Get list of staged files
            result = subprocess.run(
                ['git', 'diff', '--cached', '--name-status'],
                capture_output=True,
                text=True,
                cwd=self.repo_path,
                timeout=5
            )

            if result.returncode != 0:
                return changes

            # Parse files to process
            files_to_process = []
            for line in result.stdout.strip().split('\n'):
                if not line:
                    continue
                parts = line.split('\t', 1)
                if len(parts) == 2:
                    change_type, path = parts
                    files_to_process.append((change_type, path))

            # Process files in parallel
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = {
                    executor.submit(self._analyze_file, path, change_type): (path, change_type)
                    for change_type, path in files_to_process
                }

                for future in as_completed(futures):
                    path, change_type = futures[future]
                    try:
                        file_info = future.result()
                        changes["files"].append(file_info)
                        changes["stats"]["additions"] += file_info.get("additions", 0)
                        changes["stats"]["deletions"] += file_info.get("deletions", 0)
                    except Exception as e:
                        changes["files"].append({
                            "path": path,
                            "change_type": change_type,
                            "diff": f"Error: {str(e)}",
                            "additions": 0,
                            "deletions": 0
                        })

            changes["stats"]["files_changed"] = len(changes["files"])

            return changes

        except Exception as e:
            changes["diff"] = f"Error: {str(e)}"
            return changes

    def _analyze_file(self, path: str, change_type: str) -> Dict[str, Any]:
        """
        Analyze a single file in detail (runs in parallel)

        Args:
            path: File path
            change_type: Change type (A, M, D)

        Returns:
            Dictionary with file analysis including actual code content
        """
        file_info = {
            "path": path,
            "change_type": change_type,
            "diff": "",
            "additions": 0,
            "deletions": 0,
            "code_changes": []
        }

        try:
            # Get full diff for this file
            result = subprocess.run(
                ['git', 'diff', '--cached', '--', path],
                capture_output=True,
                text=True,
                cwd=self.repo_path,
                timeout=5
            )

            if result.returncode == 0:
                diff = result.stdout

                # Extract ALL code changes (no truncation)
                added_lines = []
                removed_lines = []

                for line in diff.split('\n'):
                    if line.startswith('+') and not line.startswith('+++'):
                        file_info["additions"] += 1
                        added_lines.append(line[1:])  # Keep full line, no limit
                    elif line.startswith('-') and not line.startswith('---'):
                        file_info["deletions"] += 1
                        removed_lines.append(line[1:])  # Keep full line, no limit

                # Build code changes summary with complete content
                if change_type == 'A':
                    file_info["code_changes"].append(f"New file with {file_info['additions']} lines")
                    if added_lines:
                        file_info["code_changes"].append("Code added:")
                        file_info["code_changes"].extend(added_lines)

                elif change_type == 'M':
                    file_info["code_changes"].append(f"Modified: +{file_info['additions']} -{file_info['deletions']} lines")
                    if added_lines:
                        file_info["code_changes"].append("\nAdded:")
                        file_info["code_changes"].extend(added_lines)
                    if removed_lines:
                        file_info["code_changes"].append("\nRemoved:")
                        file_info["code_changes"].extend(removed_lines)

                elif change_type == 'D':
                    file_info["code_changes"].append(f"Deleted file with {file_info['deletions']} lines")
                    if removed_lines:
                        file_info["code_changes"].append("Code removed:")
                        file_info["code_changes"].extend(removed_lines)

                file_info["diff"] = "\n".join(file_info["code_changes"])

        except Exception as e:
            file_info["diff"] = f"Error analyzing: {str(e)}"

        return file_info

    def _head_exists(self) -> bool:
        """Check if HEAD exists"""
        try:
            self.repo.head.commit
            return True
        except ValueError:
            return False

    def get_unstaged_changes(self) -> Dict[str, Any]:
        """Get unstaged changes"""
        changes = {"files": [], "diff": ""}

        try:
            unstaged_diff = self.repo.index.diff(None, create_patch=True)
            for diff_item in unstaged_diff:
                changes["files"].append({
                    "path": diff_item.a_path,
                    "change_type": diff_item.change_type or "M",
                    "diff": diff_item.diff.decode('utf-8', errors='ignore') if diff_item.diff else ""
                })
        except Exception:
            pass

        return changes

    def get_untracked_files(self) -> List[str]:
        """Get untracked files"""
        return self.repo.untracked_files

    def get_all_changes(self) -> Dict[str, Any]:
        """Get all changes"""
        staged = self.get_staged_changes()
        unstaged = self.get_unstaged_changes()
        untracked = self.get_untracked_files()

        return {
            "staged": staged,
            "unstaged": unstaged,
            "untracked": untracked,
            "has_changes": bool(staged["files"] or unstaged["files"] or untracked)
        }

    def get_commit_context(self) -> str:
        """
        Get detailed commit context with parallel file analysis

        Returns:
            Comprehensive change description with actual code content
        """
        changes = self.get_all_changes()

        if not changes["has_changes"]:
            return "No changes detected"

        context = []

        # Detailed file-by-file breakdown with actual code
        if changes["staged"]["files"]:
            context.append(f"=== {len(changes['staged']['files'])} Files Changed ===\n")

            for file in changes["staged"]["files"]:
                context.append(f"\n {file['path']} ({file['change_type']})")
                context.append(f"   +{file.get('additions', 0)} -{file.get('deletions', 0)} lines")

                # Include actual code changes
                if file.get('diff'):
                    context.append(f"\n{file['diff']}\n")

            # Overall stats
            total_add = changes["staged"]["stats"].get("additions", 0)
            total_del = changes["staged"]["stats"].get("deletions", 0)
            context.append(f"\n Total: +{total_add} -{total_del} lines across {len(changes['staged']['files'])} files")

        return "\n".join(context)

    @staticmethod
    def _decode_diff(diff_bytes: bytes) -> str:
        """Decode diff bytes"""
        if not diff_bytes:
            return ""
        return diff_bytes.decode('utf-8', errors='ignore')