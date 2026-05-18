#!/usr/bin/env python3
"""Generate summarized frontend release notes from Git tags and commit messages."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable


SEMVER_RE = re.compile(
    r"(?P<prefix>^|[/@_-])v?(?P<version>\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?)$"
)


@dataclass(frozen=True)
class Commit:
    sha: str
    subject: str
    author_date: str


@dataclass(frozen=True)
class VersionInfo:
    version: str
    ref: str
    source: str
    confidence: str


CATEGORY_LABELS = {
    "zh": {
        "Breaking Changes": "破坏性变更",
        "Features": "功能更新",
        "Fixes": "问题修复",
        "Performance": "性能优化",
        "Refactors": "重构调整",
        "Docs": "文档更新",
        "Tests": "测试调整",
        "Build/CI": "构建与 CI",
        "Chores": "工程维护",
        "Styles": "样式调整",
        "Reverts": "回滚",
        "Other": "其他更新",
    },
    "en": {
        "Breaking Changes": "Breaking Changes",
        "Features": "Features",
        "Fixes": "Fixes",
        "Performance": "Performance",
        "Refactors": "Refactors",
        "Docs": "Docs",
        "Tests": "Tests",
        "Build/CI": "Build/CI",
        "Chores": "Chores",
        "Styles": "Styles",
        "Reverts": "Reverts",
        "Other": "Other",
    },
}

CATEGORY_INTENT_ZH = {
    "Breaking Changes": "包含需要重点关注的兼容性变化",
    "Features": "新增或增强了用户可感知的功能能力",
    "Fixes": "修复了已知问题，提升了使用稳定性",
    "Performance": "优化了性能表现和运行效率",
    "Refactors": "整理了内部实现，为后续迭代降低维护成本",
    "Docs": "补充或修正文档内容",
    "Tests": "完善了测试覆盖或测试流程",
    "Build/CI": "调整了构建、发布或持续集成流程",
    "Chores": "完成了依赖、配置或工程维护事项",
    "Styles": "调整了样式或代码格式",
    "Reverts": "回滚了此前变更",
    "Other": "包含若干其他更新",
}

CATEGORY_INTENT_EN = {
    "Breaking Changes": "includes compatibility changes that need attention",
    "Features": "adds or improves user-facing capabilities",
    "Fixes": "fixes known issues and improves stability",
    "Performance": "improves runtime performance or efficiency",
    "Refactors": "cleans up internal implementation for maintainability",
    "Docs": "updates documentation",
    "Tests": "improves test coverage or test workflows",
    "Build/CI": "updates build, release, or CI workflows",
    "Chores": "handles dependency, configuration, or maintenance work",
    "Styles": "updates styles or formatting",
    "Reverts": "reverts earlier changes",
    "Other": "contains other updates",
}


def run(cmd: list[str], cwd: Path, check: bool = True) -> str:
    result = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"{' '.join(cmd)} failed: {detail}")
    return result.stdout.strip()


def is_git_repo(path: Path) -> bool:
    return path.exists() and (path / ".git").exists()


def prepare_repo(source: str, branch: str | None) -> tuple[Path, tempfile.TemporaryDirectory[str] | None]:
    path = Path(source).expanduser()
    if is_git_repo(path):
        repo = path.resolve()
        run(["git", "fetch", "--tags", "--quiet"], repo, check=False)
        if branch:
            run(["git", "checkout", branch], repo)
        return repo, None

    tempdir = tempfile.TemporaryDirectory(prefix="release-notes-")
    clone_cmd = ["git", "clone", "--quiet", "--tags"]
    if branch:
        clone_cmd.extend(["--branch", branch])
    clone_cmd.extend([source, tempdir.name])
    subprocess.run(clone_cmd, text=True, capture_output=True, check=True)
    return Path(tempdir.name), tempdir


def semver_key(version: str) -> tuple[int, int, int, int, str]:
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)(?:[-+](.*))?$", version)
    if not match:
        return 0, 0, 0, 0, version
    suffix = match.group(4) or ""
    nums = [int(match.group(index)) for index in range(1, 4)]
    stable_rank = 1 if not suffix else 0
    return nums[0], nums[1], nums[2], stable_rank, suffix


def extract_semver(tag: str) -> str | None:
    match = SEMVER_RE.search(tag)
    if not match:
        return None
    return match.group("version")


def list_semver_tags(repo: Path) -> list[tuple[str, str]]:
    tags = run(["git", "tag", "--list"], repo, check=False).splitlines()
    parsed = []
    for tag in tags:
        version = extract_semver(tag.strip())
        if version:
            parsed.append((tag.strip(), version))
    return sorted(parsed, key=lambda item: semver_key(item[1]))


def find_manifest_version(repo: Path, frontend_path: str | None) -> tuple[str, Path] | None:
    candidates: list[Path] = []
    if frontend_path:
        candidates.append(Path(frontend_path) / "package.json")
    candidates.extend(
        [
            Path("package.json"),
            Path("apps/web/package.json"),
            Path("packages/web/package.json"),
            Path("frontend/package.json"),
            Path("web/package.json"),
        ]
    )

    seen: set[Path] = set()
    for rel in candidates:
        if rel in seen:
            continue
        seen.add(rel)
        manifest = repo / rel
        if not manifest.exists():
            continue
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except Exception:
            continue
        version = data.get("version")
        if isinstance(version, str) and version.strip():
            return version.strip(), rel
    return None


def detect_version(
    repo: Path,
    requested_version: str | None,
    frontend_path: str | None,
) -> tuple[VersionInfo, str | None]:
    tags = list_semver_tags(repo)
    previous_ref: str | None = None

    if requested_version:
        wanted = requested_version.lstrip("v")
        for index, (tag, version) in enumerate(tags):
            if tag == requested_version or version == wanted:
                if index > 0:
                    previous_ref = tags[index - 1][0]
                return VersionInfo(version, tag, "git tag", "high"), previous_ref
        return VersionInfo(requested_version, requested_version, "user input", "medium"), None

    if tags:
        latest_index = len(tags) - 1
        if latest_index > 0:
            previous_ref = tags[latest_index - 1][0]
        latest_tag, latest_version = tags[latest_index]
        return VersionInfo(latest_version, latest_tag, "git tag", "high"), previous_ref

    manifest = find_manifest_version(repo, frontend_path)
    if manifest:
        version, manifest_path = manifest
        return VersionInfo(version, "HEAD", f"{manifest_path}", "medium"), None

    return VersionInfo("unversioned-HEAD", "HEAD", "git HEAD", "low"), None


def git_log(repo: Path, rev_range: str, limit: int) -> list[Commit]:
    fmt = "%h%x1f%s%x1f%ad"
    cmd = ["git", "log", "--date=short", f"--pretty=format:{fmt}", rev_range]
    if not rev_range:
        cmd = ["git", "log", "--date=short", f"--pretty=format:{fmt}", f"-n{limit}"]
    output = run(cmd, repo, check=False)
    commits = []
    for line in output.splitlines():
        parts = line.split("\x1f")
        if len(parts) == 3:
            commits.append(Commit(parts[0], parts[1], parts[2]))
    return commits[:limit]


def categorize(subject: str) -> str:
    lowered = subject.lower()
    if "breaking change" in lowered or lowered.startswith(("breaking:", "!:")):
        return "Breaking Changes"
    conventional = re.match(r"(?P<type>[a-z]+)(?:\([^)]+\))?!?:", lowered)
    if conventional:
        commit_type = conventional.group("type")
        return {
            "feat": "Features",
            "fix": "Fixes",
            "perf": "Performance",
            "refactor": "Refactors",
            "docs": "Docs",
            "test": "Tests",
            "build": "Build/CI",
            "ci": "Build/CI",
            "chore": "Chores",
            "style": "Styles",
            "revert": "Reverts",
        }.get(commit_type, "Other")
    if any(word in lowered for word in ("fix", "bug", "hotfix")):
        return "Fixes"
    if any(word in lowered for word in ("add", "new", "support", "enable")):
        return "Features"
    return "Other"


def strip_conventional_prefix(subject: str) -> str:
    return re.sub(r"^[a-z]+(?:\([^)]+\))?!?:\s*", "", subject, flags=re.IGNORECASE).strip()


def group_commits(commits: Iterable[Commit]) -> dict[str, list[Commit]]:
    grouped: dict[str, list[Commit]] = {}
    for commit in commits:
        grouped.setdefault(categorize(commit.subject), []).append(commit)
    return grouped


def build_summary_sentences(grouped: dict[str, list[Commit]], commit_count: int, language: str) -> list[str]:
    active_categories = [category for category, items in grouped.items() if items]
    ordered_categories = [
        category
        for category in category_order()
        if category in active_categories
    ]
    if not ordered_categories:
        return ["本次版本没有检测到可总结的提交说明。"] if language == "zh" else ["No commit messages were found to summarize for this release."]

    if language == "zh":
        labels = CATEGORY_LABELS["zh"]
        intents = CATEGORY_INTENT_ZH
        main_parts = [f"{labels[category]} {len(grouped[category])} 项" for category in ordered_categories[:5]]
        first = f"本次版本包含 {commit_count} 条提交说明，主要覆盖" + "、".join(main_parts) + "。"
        second_parts = [intents[category] for category in ordered_categories[:3]]
        second = "整体来看，本次发布" + "，并且".join(second_parts) + "。"
        return [first, second]

    labels = CATEGORY_LABELS["en"]
    intents = CATEGORY_INTENT_EN
    main_parts = [f"{len(grouped[category])} {labels[category].lower()}" for category in ordered_categories[:5]]
    first = f"This release includes {commit_count} commit messages, mainly covering " + ", ".join(main_parts) + "."
    second_parts = [intents[category] for category in ordered_categories[:3]]
    second = "Overall, this release " + ", and ".join(second_parts) + "."
    return [first, second]


def category_order() -> list[str]:
    return [
        "Breaking Changes",
        "Features",
        "Fixes",
        "Performance",
        "Refactors",
        "Docs",
        "Tests",
        "Build/CI",
        "Chores",
        "Styles",
        "Reverts",
        "Other",
    ]


def heading(text: str, language: str) -> str:
    headings = {
        "zh": {
            "release": "版本",
            "metadata": "版本信息",
            "summary": "版本说明",
            "highlights": "更新明细",
            "commits": "提交说明列表",
            "notes": "注意事项",
        },
        "en": {
            "release": "Release",
            "metadata": "Release Info",
            "summary": "Release Summary",
            "highlights": "Highlights",
            "commits": "Commit Message List",
            "notes": "Notes",
        },
    }
    return headings[language][text]


def metadata_lines(
    source: str,
    version: VersionInfo,
    rev_range: str,
    commit_count: int,
    language: str,
) -> list[str]:
    today = datetime.now().strftime("%Y-%m-%d")
    current_range = rev_range or f"latest {commit_count} commits"
    if language == "zh":
        return [
            f"- 发布日期: {today}",
            f"- 仓库: `{source}`",
            f"- 版本来源: {version.source} ({version.confidence} confidence)",
            f"- 提交范围: `{current_range}`",
        ]
    return [
        f"- Date: {today}",
        f"- Repository: `{source}`",
        f"- Version source: {version.source} ({version.confidence} confidence)",
        f"- Range: `{current_range}`",
    ]


def build_markdown(
    source: str,
    version: VersionInfo,
    previous_ref: str | None,
    to_ref: str,
    commits: Iterable[Commit],
    rev_range: str,
    language: str,
    summary_only: bool,
) -> str:
    commits = list(commits)
    grouped = group_commits(commits)
    labels = CATEGORY_LABELS[language]

    lines = [
        f"# {heading('release', language)} {version.version}",
        "",
        f"## {heading('metadata', language)}",
        "",
    ]
    lines.extend(metadata_lines(source, version, rev_range, len(commits), language))
    lines.extend(["", f"## {heading('summary', language)}", ""])
    lines.extend(f"- {sentence}" for sentence in build_summary_sentences(grouped, len(commits), language))

    if not commits:
        lines.extend(["", "No commits were found for this range." if language == "en" else "当前版本范围内没有检测到提交。"])
    elif not summary_only:
        lines.extend(["", f"## {heading('highlights', language)}"])
        for category in category_order():
            items = grouped.get(category)
            if not items:
                continue
            lines.extend(["", f"### {labels[category]}"])
            representative_items = items[:6]
            for commit in representative_items:
                lines.append(f"- {strip_conventional_prefix(commit.subject)}")
            if len(items) > len(representative_items):
                more = len(items) - len(representative_items)
                lines.append(f"- {'另有' if language == 'zh' else 'Plus'} {more} {'项相关提交' if language == 'zh' else 'related commits'}")

    if summary_only:
        notes = release_notes(version, previous_ref, language)
        if notes:
            lines.extend(["", f"## {heading('notes', language)}", ""])
            lines.extend(f"- {note}" for note in notes)
        return "\n".join(lines)

    lines.extend(["", f"## {heading('commits', language)}", ""])
    if commits:
        for commit in commits:
            lines.append(f"- `{commit.sha}` {commit.author_date} {commit.subject}")
    else:
        lines.append("- No commits found." if language == "en" else "- 没有检测到提交。")

    notes = release_notes(version, previous_ref, language)
    if notes:
        lines.extend(["", f"## {heading('notes', language)}", ""])
        lines.extend(f"- {note}" for note in notes)

    return "\n".join(lines)


def release_notes(version: VersionInfo, previous_ref: str | None, language: str) -> list[str]:
    notes = []
    if version.confidence != "high":
        notes.append(
            "Version was not detected from a semantic Git tag; verify the version before publishing."
            if language == "en"
            else "版本号不是从语义化 Git tag 中识别得到，发布前请人工确认。"
        )
    if previous_ref is None:
        notes.append(
            "No previous release tag was found; the commit range may be broader or draft-only."
            if language == "en"
            else "没有找到上一个发布 tag，提交范围可能偏宽，适合作为草稿继续确认。"
        )
    return notes


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="Git URL or local repository path")
    parser.add_argument("--branch", help="Branch to checkout for remote clones or local repos")
    parser.add_argument("--version", help="Version/tag to report instead of auto-detecting latest")
    parser.add_argument("--from", dest="from_ref", help="Start ref for commit range")
    parser.add_argument("--to", dest="to_ref", help="End ref for commit range")
    parser.add_argument("--frontend-path", help="Frontend subdirectory containing package.json")
    parser.add_argument("--limit", type=int, default=200, help="Maximum commits to include")
    parser.add_argument("--language", choices=["zh", "en"], default="zh", help="Release note language")
    parser.add_argument("--summary-only", action="store_true", help="Only print summarized version notes")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    tempdir = None
    try:
        repo, tempdir = prepare_repo(args.repo, args.branch)
        version, previous_ref = detect_version(repo, args.version, args.frontend_path)

        from_ref = args.from_ref or previous_ref
        to_ref = args.to_ref or version.ref
        if from_ref:
            rev_range = f"{from_ref}..{to_ref}"
            commits = git_log(repo, rev_range, args.limit)
        else:
            rev_range = ""
            commits = git_log(repo, rev_range, args.limit)

        data = {
            "repository": args.repo,
            "version": version.__dict__,
            "from": from_ref,
            "to": to_ref,
            "range": rev_range,
            "commit_count": len(commits),
            "summary": build_summary_sentences(group_commits(commits), len(commits), args.language),
            "commits": [commit.__dict__ for commit in commits],
        }
        if args.format == "json":
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            print(build_markdown(args.repo, version, from_ref, to_ref, commits, rev_range, args.language, args.summary_only))
        return 0
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() if exc.stderr else str(exc)
        print(f"error: {detail}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        if tempdir is not None:
            tempdir.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
