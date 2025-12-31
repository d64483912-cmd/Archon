#!/usr/bin/env python3
"""
Database Abstraction Migration Progress Report
==============================================

Professional tool for measuring refactoring completion percentage.
Based on Branch by Abstraction technique (Martin Fowler) and
Data Reconciliation validation (Telmai best practices).

Usage:
    cd python
    uv run python scripts/migration_progress_report.py
"""

import subprocess
import re
from pathlib import Path
from dataclasses import dataclass
from typing import Optional
import json
from datetime import datetime


@dataclass
class FileMetrics:
    """Metrics for a single file."""
    file_path: str
    table_calls: int
    from_calls: int
    rpc_calls: int
    total_calls: int

    @property
    def display_path(self) -> str:
        return self.file_path.replace("src/", "")


@dataclass
class CategoryMetrics:
    """Metrics for a category of files."""
    name: str
    description: str
    files: list[FileMetrics]

    @property
    def total_calls(self) -> int:
        return sum(f.total_calls for f in self.files)

    @property
    def file_count(self) -> int:
        return len(self.files)


@dataclass
class MigrationReport:
    """Complete migration progress report."""
    timestamp: str

    # Repository layer
    interfaces_total: int
    interfaces_implemented: int

    supabase_repos_total: int
    supabase_repos_implemented: int

    postgres_repos_total: int
    postgres_repos_implemented: int

    inmemory_repos_total: int
    inmemory_repos_implemented: int

    # Direct Supabase calls
    abstraction_layer_calls: int
    core_scope_calls: int
    optional_scope_calls: int

    # File breakdown
    core_files: list[FileMetrics]
    optional_files: list[FileMetrics]

    @property
    def repository_completion(self) -> float:
        """Overall repository implementation completion."""
        total = self.supabase_repos_total + self.postgres_repos_total + self.inmemory_repos_total
        implemented = self.supabase_repos_implemented + self.postgres_repos_implemented + self.inmemory_repos_implemented
        return (implemented / total * 100) if total > 0 else 0

    @property
    def core_migration_completion(self) -> float:
        """Core scope migration completion (excluding optional)."""
        total = self.abstraction_layer_calls + self.core_scope_calls
        return (self.abstraction_layer_calls / total * 100) if total > 0 else 0

    @property
    def full_migration_completion(self) -> float:
        """Full migration completion (including optional)."""
        total = self.abstraction_layer_calls + self.core_scope_calls + self.optional_scope_calls
        return (self.abstraction_layer_calls / total * 100) if total > 0 else 0

    @property
    def core_calls_remaining(self) -> int:
        return self.core_scope_calls

    @property
    def optional_calls_remaining(self) -> int:
        return self.optional_scope_calls


def run_grep(pattern: str, path: str, exclude: Optional[str] = None) -> list[str]:
    """Run grep and return matching lines."""
    cmd = f'grep -rn "{pattern}" {path} --include="*.py"'
    if exclude:
        cmd += f' | grep -v "{exclude}"'

    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=".")
    return [line for line in result.stdout.strip().split("\n") if line]


def count_files_in_dir(pattern: str) -> int:
    """Count Python files matching pattern."""
    files = list(Path(".").glob(pattern))
    return len([f for f in files if f.name != "__init__.py"])


def parse_grep_results(lines: list[str]) -> dict[str, FileMetrics]:
    """Parse grep results into file metrics."""
    file_counts: dict[str, dict[str, int]] = {}

    for line in lines:
        if not line:
            continue
        parts = line.split(":", 2)
        if len(parts) >= 2:
            file_path = parts[0]
            if file_path not in file_counts:
                file_counts[file_path] = {"table": 0, "from": 0, "rpc": 0}

            if ".table(" in line:
                file_counts[file_path]["table"] += 1
            elif ".from_(" in line:
                file_counts[file_path]["from"] += 1
            elif ".rpc(" in line:
                file_counts[file_path]["rpc"] += 1

    result = {}
    for path, counts in file_counts.items():
        total = counts["table"] + counts["from"] + counts["rpc"]
        result[path] = FileMetrics(
            file_path=path,
            table_calls=counts["table"],
            from_calls=counts["from"],
            rpc_calls=counts["rpc"],
            total_calls=total
        )
    return result


def generate_report() -> MigrationReport:
    """Generate complete migration progress report."""

    # Count repository files
    interfaces = count_files_in_dir("src/core/domain/interfaces/*.py")
    supabase_repos = count_files_in_dir("src/core/infrastructure/supabase/*.py")
    postgres_repos = count_files_in_dir("src/core/infrastructure/postgres/*.py")
    inmemory_repos = count_files_in_dir("src/core/infrastructure/memory/*.py")

    # Expected counts (based on interfaces)
    expected_repos = interfaces  # Each interface should have implementations

    # Get grep results for different scopes
    abstraction_lines = run_grep(r"\.table(\|\.from_(\|\.rpc(", "src/core/infrastructure/")
    all_lines = run_grep(r"\.table(\|\.from_(\|\.rpc(", "src/")

    # Parse and categorize
    all_metrics = parse_grep_results(all_lines)

    core_files = []
    optional_files = []
    abstraction_calls = 0

    for path, metrics in all_metrics.items():
        if "src/core/infrastructure/" in path:
            abstraction_calls += metrics.total_calls
        elif "agent_work_orders" in path:
            optional_files.append(metrics)
        else:
            core_files.append(metrics)

    # Sort by call count (descending)
    core_files.sort(key=lambda x: x.total_calls, reverse=True)
    optional_files.sort(key=lambda x: x.total_calls, reverse=True)

    return MigrationReport(
        timestamp=datetime.now().isoformat(),
        interfaces_total=interfaces,
        interfaces_implemented=interfaces,  # All interfaces exist
        supabase_repos_total=expected_repos,
        supabase_repos_implemented=supabase_repos,
        postgres_repos_total=expected_repos,
        postgres_repos_implemented=postgres_repos,
        inmemory_repos_total=expected_repos,
        inmemory_repos_implemented=inmemory_repos,
        abstraction_layer_calls=abstraction_calls,
        core_scope_calls=sum(f.total_calls for f in core_files),
        optional_scope_calls=sum(f.total_calls for f in optional_files),
        core_files=core_files,
        optional_files=optional_files,
    )


def print_progress_bar(percentage: float, width: int = 40, label: str = "") -> str:
    """Generate ASCII progress bar."""
    filled = int(width * percentage / 100)
    bar = "[" + "=" * filled + "-" * (width - filled) + "]"
    return f"{bar} {percentage:.1f}% {label}"


def print_report(report: MigrationReport) -> None:
    """Print formatted report to console."""

    print("\n" + "=" * 70)
    print(" DATABASE ABSTRACTION MIGRATION - PROGRESS REPORT")
    print("=" * 70)
    print(f" Generated: {report.timestamp}")
    print("=" * 70)

    # Executive Summary
    print("\n## EXECUTIVE SUMMARY\n")
    print(print_progress_bar(report.core_migration_completion, label="Core Scope"))
    print(print_progress_bar(report.full_migration_completion, label="Full Scope"))
    print(print_progress_bar(report.repository_completion, label="Repository Layer"))

    # Repository Layer
    print("\n## REPOSITORY LAYER IMPLEMENTATION\n")
    print(f"{'Component':<25} {'Implemented':<15} {'Expected':<15} {'Status'}")
    print("-" * 70)
    print(f"{'Interfaces':<25} {report.interfaces_implemented:<15} {report.interfaces_total:<15} {'[OK]' if report.interfaces_implemented >= report.interfaces_total else '[!]'}")
    print(f"{'Supabase Repositories':<25} {report.supabase_repos_implemented:<15} {report.supabase_repos_total:<15} {'[OK]' if report.supabase_repos_implemented >= report.supabase_repos_total else '[!] MISSING'}")
    print(f"{'PostgreSQL Repositories':<25} {report.postgres_repos_implemented:<15} {report.postgres_repos_total:<15} {'[OK]' if report.postgres_repos_implemented >= report.postgres_repos_total else '[!]'}")
    print(f"{'InMemory Repositories':<25} {report.inmemory_repos_implemented:<15} {report.inmemory_repos_total:<15} {'[OK]' if report.inmemory_repos_implemented >= report.inmemory_repos_total else '[!] MISSING'}")

    # Direct Supabase Calls
    print("\n## DIRECT SUPABASE CALLS ANALYSIS\n")
    print(f"{'Category':<35} {'Calls':<10} {'Status'}")
    print("-" * 70)
    print(f"{'Abstraction Layer (completed)':<35} {report.abstraction_layer_calls:<10} [OK] Properly encapsulated")
    print(f"{'Core Scope (needs migration)':<35} {report.core_scope_calls:<10} {'[OK]' if report.core_scope_calls == 0 else '[!] NEEDS WORK'}")
    print(f"{'Optional Scope (agent_work_orders)':<35} {report.optional_scope_calls:<10} {'[OK]' if report.optional_scope_calls == 0 else '[~] Optional'}")

    # Files Needing Migration (Core)
    if report.core_files:
        print("\n## FILES REQUIRING MIGRATION (Core Scope)\n")
        print(f"{'File':<55} {'Calls':<10}")
        print("-" * 70)
        for f in report.core_files:
            status = "[HIGH]" if f.total_calls >= 4 else "[MED]" if f.total_calls >= 2 else "[LOW]"
            print(f"{f.display_path:<55} {f.total_calls:<10} {status}")

    # Files in Optional Scope
    if report.optional_files:
        print("\n## FILES IN OPTIONAL SCOPE (agent_work_orders)\n")
        print(f"{'File':<55} {'Calls':<10}")
        print("-" * 70)
        for f in report.optional_files:
            print(f"{f.display_path:<55} {f.total_calls:<10}")

    # Summary Statistics
    print("\n## SUMMARY STATISTICS\n")
    print(f"  Core Migration Completion:     {report.core_migration_completion:.1f}%")
    print(f"  Full Migration Completion:     {report.full_migration_completion:.1f}%")
    print(f"  Repository Layer Completion:   {report.repository_completion:.1f}%")
    print(f"")
    print(f"  Calls in Abstraction Layer:    {report.abstraction_layer_calls}")
    print(f"  Calls Remaining (Core):        {report.core_calls_remaining}")
    print(f"  Calls Remaining (Optional):    {report.optional_calls_remaining}")
    print(f"  Files Needing Work (Core):     {len(report.core_files)}")

    # Recommendations
    print("\n## RECOMMENDATIONS\n")
    if report.core_scope_calls > 0:
        print("  1. [HIGH] Complete core scope migration ({} calls in {} files)".format(
            report.core_scope_calls, len(report.core_files)))
    if report.supabase_repos_implemented < report.supabase_repos_total:
        print("  2. [HIGH] Implement missing Supabase repositories ({} missing)".format(
            report.supabase_repos_total - report.supabase_repos_implemented))
    if report.inmemory_repos_implemented < report.inmemory_repos_total:
        print("  3. [MED] Implement InMemory repositories for testing ({} missing)".format(
            report.inmemory_repos_total - report.inmemory_repos_implemented))
    if report.optional_scope_calls > 0:
        print("  4. [LOW] Consider abstracting agent_work_orders ({} calls)".format(
            report.optional_scope_calls))

    if report.core_scope_calls == 0 and report.supabase_repos_implemented >= report.supabase_repos_total:
        print("  [OK] Core migration is COMPLETE!")

    print("\n" + "=" * 70)
    print(" END OF REPORT")
    print("=" * 70 + "\n")


def export_json(report: MigrationReport, output_path: str = "migration_report.json") -> None:
    """Export report as JSON for integration with other tools."""
    data = {
        "timestamp": report.timestamp,
        "completion": {
            "core_scope_percent": round(report.core_migration_completion, 1),
            "full_scope_percent": round(report.full_migration_completion, 1),
            "repository_layer_percent": round(report.repository_completion, 1),
        },
        "repository_layer": {
            "interfaces": {"implemented": report.interfaces_implemented, "total": report.interfaces_total},
            "supabase": {"implemented": report.supabase_repos_implemented, "total": report.supabase_repos_total},
            "postgres": {"implemented": report.postgres_repos_implemented, "total": report.postgres_repos_total},
            "inmemory": {"implemented": report.inmemory_repos_implemented, "total": report.inmemory_repos_total},
        },
        "direct_calls": {
            "abstraction_layer": report.abstraction_layer_calls,
            "core_scope_remaining": report.core_scope_calls,
            "optional_scope_remaining": report.optional_scope_calls,
        },
        "files_needing_migration": [
            {"path": f.file_path, "calls": f.total_calls} for f in report.core_files
        ],
    }

    with open(output_path, "w") as f:
        json.dump(data, f, indent=2)

    print(f"[OK] JSON report exported to: {output_path}")


if __name__ == "__main__":
    import sys

    report = generate_report()
    print_report(report)

    # Export JSON if requested
    if "--json" in sys.argv:
        export_json(report)
