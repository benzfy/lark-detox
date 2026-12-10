"""Core detox, toggle, backup, and restore operations for lark-cli skills."""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .config import DetoxConfig
from .templates import (
    DEFAULT_AGENT_SKILL_DIRS,
    DETOXED_LARK_DOC_SKILL,
    DETOXED_LARK_DOC_WORKFLOW_STUB,
    LARK_DOC_WORKFLOW_RELPATH,
    LEGACY_RULE_FILES,
    MANAGED_MARKER,
    RULE_BLOCK,
    RULE_END_MARKER,
    RULE_START_MARKER,
    SLIM_DESCRIPTIONS,
    SUITE_SKILL_NAME,
)


@dataclass
class SkillInfo:
    name: str
    enabled: bool
    path: Path
    description: str
    managed: bool
    has_backup: bool


@dataclass
class SymlinkDirSummary:
    directory: Path
    disabled_links: int = 0
    broken_links: list[str] = field(default_factory=list)


@dataclass
class ApplyReport:
    disabled: list[str] = field(default_factory=list)
    enabled: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    detoxed_doc: bool = False
    detoxed_workflow: bool = False
    slimmed: list[str] = field(default_factory=list)
    rules_updated: list[Path] = field(default_factory=list)
    rules_cleaned: list[Path] = field(default_factory=list)
    gemini_updated: bool = False
    dry_run: bool = False


@dataclass
class RestoreReport:
    re_enabled: list[str] = field(default_factory=list)
    restored_files: list[str] = field(default_factory=list)
    rules_cleaned: list[Path] = field(default_factory=list)
    gemini_cleaned: bool = False


def is_lark_skill_dir(path: Path) -> bool:
    return path.is_dir() and path.name.startswith("lark-") and (path / "SKILL.md").is_file()


def normalize_skill_name(name: str) -> str:
    cleaned = name.strip().rstrip("/")
    if not cleaned.startswith("lark-"):
        return f"lark-{cleaned}"
    return cleaned


def extract_frontmatter_description(text: str) -> str:
    """Extract the YAML frontmatter description value without external dependencies."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return ""
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return ""

    fm_lines = lines[1:end_idx]
    for i, line in enumerate(fm_lines):
        m = re.match(r"^description:\s*(.*)$", line)
        if not m:
            continue
        rest = m.group(1).strip()
        if rest in (">", ">-", "|", "|-", ""):
            collected: list[str] = []
            for j in range(i + 1, len(fm_lines)):
                sub = fm_lines[j]
                if sub.strip() == "":
                    collected.append("")
                elif sub.startswith((" ", "\t")):
                    collected.append(sub.strip())
                else:
                    break
            return " ".join(part for part in collected if part).strip()
        if (rest.startswith('"') and rest.endswith('"')) or (
            rest.startswith("'") and rest.endswith("'")
        ):
            return rest[1:-1]
        return rest
    return ""


def replace_frontmatter_description(text: str, new_description: str) -> str:
    """Replace the frontmatter description and mark the file as managed by lark-detox."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return text

    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return text

    fm_lines = lines[1:end_idx]
    body_lines = lines[end_idx + 1 :]

    escaped = new_description.replace("\\", "\\\\").replace('"', '\\"')
    new_fm: list[str] = []
    i = 0
    replaced = False
    while i < len(fm_lines):
        line = fm_lines[i]
        m = re.match(r"^description:\s*(.*)$", line)
        if m and not replaced:
            rest = m.group(1).strip()
            new_fm.append(f'description: "{escaped}"')
            replaced = True
            i += 1
            if rest in (">", ">-", "|", "|-", ""):
                while i < len(fm_lines):
                    nxt = fm_lines[i]
                    if nxt.strip() == "" or nxt.startswith((" ", "\t")):
                        i += 1
                    else:
                        break
            continue
        new_fm.append(line)
        i += 1

    if not replaced:
        new_fm.append(f'description: "{escaped}"')

    if MANAGED_MARKER not in "\n".join(body_lines[:3]):
        body_lines = [MANAGED_MARKER, *body_lines]

    return "\n".join(["---", *new_fm, "---", *body_lines]) + "\n"


def is_managed_skill_md(text: str) -> bool:
    return MANAGED_MARKER in text


def backup_file_path(cfg: DetoxConfig, skill_name: str) -> Path:
    return cfg.backup_path / f"{skill_name}.SKILL.md.orig"


def backup_rel_file_path(cfg: DetoxConfig, rel_path: str) -> Path:
    return cfg.backup_path / "files" / f"{rel_path}.orig"


def _backup_if_unmanaged_to(src_file: Path, dst_backup: Path, dry_run: bool) -> None:
    content = src_file.read_text(encoding="utf-8")
    if is_managed_skill_md(content) or dry_run:
        return
    dst_backup.parent.mkdir(parents=True, exist_ok=True)
    dst_backup.write_text(content, encoding="utf-8")


def _backup_if_unmanaged(cfg: DetoxConfig, skill_name: str, skill_md: Path, dry_run: bool) -> None:
    _backup_if_unmanaged_to(skill_md, backup_file_path(cfg, skill_name), dry_run)


def _move_skill_dir(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.move(str(src), str(dst))


def _prune_empty_dirs(root: Path) -> None:
    if not root.is_dir():
        return
    for dirpath in sorted((p for p in root.rglob("*") if p.is_dir()), reverse=True):
        try:
            dirpath.rmdir()
        except OSError:
            pass
    try:
        root.rmdir()
    except OSError:
        pass


def lark_doc_workflow_state(cfg: DetoxConfig) -> str:
    workflow_md = cfg.skills_path / LARK_DOC_WORKFLOW_RELPATH
    if not workflow_md.is_file():
        return "missing"
    text = workflow_md.read_text(encoding="utf-8")
    return "detoxed" if is_managed_skill_md(text) else "official"


def list_lark_skills(cfg: DetoxConfig) -> list[SkillInfo]:
    found: dict[str, SkillInfo] = {}

    for enabled, root in ((True, cfg.skills_path), (False, cfg.disabled_path)):
        if not root.exists():
            continue
        for entry in sorted(root.iterdir(), key=lambda p: p.name):
            if not is_lark_skill_dir(entry):
                continue
            if entry.name in found:
                # Prefer enabled entry if a duplicate exists after upstream update.
                continue
            text = (entry / "SKILL.md").read_text(encoding="utf-8")
            found[entry.name] = SkillInfo(
                name=entry.name,
                enabled=enabled,
                path=entry,
                description=extract_frontmatter_description(text),
                managed=is_managed_skill_md(text),
                has_backup=backup_file_path(cfg, entry.name).exists(),
            )
    return [found[k] for k in sorted(found)]


def count_all_enabled_skills(cfg: DetoxConfig) -> int:
    if not cfg.skills_path.exists():
        return 0
    return sum(
        1
        for p in cfg.skills_path.iterdir()
        if p.is_dir() and (p / "SKILL.md").is_file()
    )


def _env_rule_paths() -> list[Path]:
    extra: list[Path] = []
    gemini_home = os.environ.get("GEMINI_HOME", "").strip()
    if gemini_home:
        extra.append(Path(gemini_home).expanduser() / "GEMINI.md")
    claude_dir = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
    if claude_dir:
        extra.append(Path(claude_dir).expanduser() / "CLAUDE.md")
    codex_home = os.environ.get("CODEX_HOME", "").strip()
    if codex_home:
        extra.append(Path(codex_home).expanduser() / "AGENTS.md")
    return extra


def _legacy_rule_paths(cfg: DetoxConfig, active_targets: list[Path]) -> list[Path]:
    """Return deprecated rule paths from v0.2.0/v0.2.1 that would double-load in Antigravity."""
    if not cfg.uses_default_rule_files:
        return []
    candidates = [Path(item).expanduser() for item in LEGACY_RULE_FILES]
    gemini_home = os.environ.get("GEMINI_HOME", "").strip()
    if gemini_home:
        candidates.append(Path(gemini_home).expanduser() / "config" / "GEMINI.md")
    active_resolved = {p.resolve(strict=False) for p in active_targets}
    seen: set[Path] = set()
    result: list[Path] = []
    for path in candidates:
        if not path.is_file():
            continue
        resolved = path.resolve(strict=False)
        if resolved in active_resolved or resolved in seen:
            continue
        seen.add(resolved)
        result.append(path)
    return result


def _env_agent_skill_dirs() -> list[Path]:
    extra: list[Path] = []
    for var, subpath in (
        ("GEMINI_HOME", ("config", "skills")),
        ("CLAUDE_CONFIG_DIR", ("skills",)),
        ("CODEX_HOME", ("skills",)),
    ):
        val = os.environ.get(var, "").strip()
        if val:
            extra.append(Path(val).expanduser().joinpath(*subpath))
    return extra


def inspect_agent_skill_symlinks(
    cfg: DetoxConfig,
    agent_dirs: list[str] | None = None,
) -> list[SymlinkDirSummary]:
    """Summarize dangling lark-* symlinks across common agent skill directories."""
    skills_root = cfg.skills_path.resolve(strict=False)
    candidates = (
        [Path(raw).expanduser() for raw in agent_dirs]
        if agent_dirs is not None
        else [*[Path(raw).expanduser() for raw in DEFAULT_AGENT_SKILL_DIRS], *_env_agent_skill_dirs()]
    )
    seen_dirs: set[Path] = set()
    results: list[SymlinkDirSummary] = []
    for directory in candidates:
        if not directory.is_dir():
            continue
        resolved_dir = directory.resolve(strict=False)
        if resolved_dir == skills_root or resolved_dir in seen_dirs:
            continue
        seen_dirs.add(resolved_dir)
        summary = SymlinkDirSummary(directory=directory)
        for entry in sorted(directory.iterdir(), key=lambda p: p.name):
            if not entry.name.startswith("lark-") or not entry.is_symlink():
                continue
            if entry.exists():
                continue
            raw_target = Path(os.readlink(entry))
            resolved_target = (
                raw_target.resolve(strict=False)
                if raw_target.is_absolute()
                else (entry.parent / raw_target).resolve(strict=False)
            )
            expected_source = skills_root / entry.name
            if resolved_target == expected_source and (cfg.disabled_path / entry.name).is_dir():
                summary.disabled_links += 1
            else:
                summary.broken_links.append(entry.name)
        if summary.disabled_links or summary.broken_links:
            results.append(summary)
    return results


def target_rule_paths(cfg: DetoxConfig, *, include_existing_only: bool = True) -> list[Path]:
    """Return deduplicated rule paths applicable to this environment."""
    candidates = cfg.resolved_rule_paths()
    if cfg.uses_default_rule_files:
        candidates = [*candidates, *_env_rule_paths()]
    seen_resolved: set[Path] = set()
    targets: list[Path] = []
    for path in candidates:
        resolved = path.resolve(strict=False)
        if resolved in seen_resolved:
            continue
        if cfg.uses_default_rule_files and include_existing_only:
            if not path.exists() and not path.parent.is_dir():
                continue
        seen_resolved.add(resolved)
        targets.append(path)
    return targets


def _upsert_rule_file(path: Path, dry_run: bool) -> bool:
    existing = path.read_text(encoding="utf-8") if path.exists() else ""

    pattern = re.compile(
        re.escape(RULE_START_MARKER) + r".*?" + re.escape(RULE_END_MARKER) + r"\n?",
        re.S,
    )
    if pattern.search(existing):
        updated = pattern.sub(RULE_BLOCK, existing, count=1)
    else:
        sep = "\n" if existing and not existing.endswith("\n") else ""
        blank = "\n" if existing.strip() else ""
        updated = f"{existing}{sep}{blank}{RULE_BLOCK}"

    if updated == existing:
        return False
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(updated, encoding="utf-8")
    return True


def _clean_rule_file(path: Path, dry_run: bool = False) -> bool:
    if not path.is_file():
        return False
    existing = path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"\n?" + re.escape(RULE_START_MARKER) + r".*?" + re.escape(RULE_END_MARKER) + r"\n?",
        re.S,
    )
    if not pattern.search(existing):
        return False
    if not dry_run:
        cleaned = pattern.sub("\n", existing).strip()
        if cleaned:
            path.write_text(cleaned + "\n", encoding="utf-8")
        else:
            path.unlink()
    return True


def is_rule_file_managed(path: Path) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    return RULE_START_MARKER in text and RULE_END_MARKER in text


def rule_files_status(cfg: DetoxConfig) -> list[tuple[Path, bool]]:
    return [(p, is_rule_file_managed(p)) for p in target_rule_paths(cfg)]


def is_gemini_md_managed(cfg: DetoxConfig) -> bool:
    return any(active for _, active in rule_files_status(cfg))


def apply_detox(cfg: DetoxConfig, dry_run: bool = False) -> ApplyReport:
    report = ApplyReport(dry_run=dry_run)
    keep_set = {normalize_skill_name(s) for s in cfg.keep_skills}

    # 1. Disable non-whitelisted lark-* skills in skills_dir.
    if cfg.skills_path.exists():
        for entry in sorted(cfg.skills_path.iterdir(), key=lambda p: p.name):
            if not is_lark_skill_dir(entry):
                continue
            if entry.name == SUITE_SKILL_NAME and entry.name not in keep_set:
                # Never silently disable `lark-cli --skills-layout suite`'s combined skill.
                report.skipped.append(entry.name)
                continue
            if entry.name not in keep_set:
                report.disabled.append(entry.name)
                if not dry_run:
                    _move_skill_dir(entry, cfg.disabled_path / entry.name)

    # 2. Re-enable whitelisted skills currently sitting in disabled_dir.
    if cfg.disabled_path.exists():
        for entry in sorted(cfg.disabled_path.iterdir(), key=lambda p: p.name):
            if not is_lark_skill_dir(entry):
                continue
            if entry.name in keep_set:
                target = cfg.skills_path / entry.name
                if not target.exists():
                    report.enabled.append(entry.name)
                    if not dry_run:
                        _move_skill_dir(entry, target)
                elif not dry_run:
                    # Upstream update reinstalled it into skills_dir; drop stale disabled copy.
                    shutil.rmtree(entry)

    # 3. Detox lark-doc SKILL.md and neutralize its bundled authoring workflow reference.
    if cfg.detox_lark_doc:
        lark_doc_md = cfg.skills_path / "lark-doc" / "SKILL.md"
        if lark_doc_md.is_file():
            current = lark_doc_md.read_text(encoding="utf-8")
            if current != DETOXED_LARK_DOC_SKILL:
                _backup_if_unmanaged(cfg, "lark-doc", lark_doc_md, dry_run)
                report.detoxed_doc = True
                if not dry_run:
                    lark_doc_md.write_text(DETOXED_LARK_DOC_SKILL, encoding="utf-8")

        workflow_md = cfg.skills_path / LARK_DOC_WORKFLOW_RELPATH
        if workflow_md.is_file():
            current_wf = workflow_md.read_text(encoding="utf-8")
            if current_wf != DETOXED_LARK_DOC_WORKFLOW_STUB:
                _backup_if_unmanaged_to(
                    workflow_md,
                    backup_rel_file_path(cfg, LARK_DOC_WORKFLOW_RELPATH),
                    dry_run,
                )
                report.detoxed_workflow = True
                if not dry_run:
                    workflow_md.write_text(DETOXED_LARK_DOC_WORKFLOW_STUB, encoding="utf-8")

    # 4. Slim verbose descriptions on remaining kept lark-* skills.
    if cfg.slim_descriptions and cfg.skills_path.exists():
        for entry in sorted(cfg.skills_path.iterdir(), key=lambda p: p.name):
            if not is_lark_skill_dir(entry):
                continue
            if entry.name not in keep_set:
                continue
            if entry.name == "lark-doc" and cfg.detox_lark_doc:
                continue
            short_desc = SLIM_DESCRIPTIONS.get(entry.name)
            if not short_desc:
                continue
            skill_md = entry / "SKILL.md"
            current = skill_md.read_text(encoding="utf-8")
            updated = replace_frontmatter_description(current, short_desc)
            if updated != current:
                _backup_if_unmanaged(cfg, entry.name, skill_md, dry_run)
                report.slimmed.append(entry.name)
                if not dry_run:
                    skill_md.write_text(updated, encoding="utf-8")

    # 5. Upsert global rule guardrails across configured/detected agent instruction files,
    #    and strip deprecated config/GEMINI.md entries from v0.2.0/v0.2.1 to avoid double loading.
    if cfg.manage_gemini_md:
        active_rules = target_rule_paths(cfg)
        for rule_path in active_rules:
            if _upsert_rule_file(rule_path, dry_run):
                report.rules_updated.append(rule_path)
        for legacy_path in _legacy_rule_paths(cfg, active_rules):
            if _clean_rule_file(legacy_path, dry_run=dry_run):
                report.rules_cleaned.append(legacy_path)
        report.gemini_updated = bool(report.rules_updated)

    return report


def enable_skills(cfg: DetoxConfig, names: list[str]) -> tuple[list[str], list[str]]:
    """Enable skills by name and add them to cfg.keep_skills. Returns (enabled, not_found)."""
    enabled: list[str] = []
    not_found: list[str] = []
    for raw in names:
        name = normalize_skill_name(raw)
        src = cfg.disabled_path / name
        dst = cfg.skills_path / name
        if src.is_dir() and (src / "SKILL.md").is_file():
            if not dst.exists():
                _move_skill_dir(src, dst)
            else:
                shutil.rmtree(src)
            if name not in cfg.keep_skills:
                cfg.keep_skills.append(name)
            enabled.append(name)
        elif dst.is_dir() and (dst / "SKILL.md").is_file():
            if name not in cfg.keep_skills:
                cfg.keep_skills.append(name)
            enabled.append(name)
        else:
            not_found.append(name)

    if enabled:
        apply_detox(cfg, dry_run=False)
    return enabled, not_found


def disable_skills(cfg: DetoxConfig, names: list[str]) -> tuple[list[str], list[str]]:
    """Disable skills by name and remove them from cfg.keep_skills. Returns (disabled, not_found)."""
    disabled: list[str] = []
    not_found: list[str] = []
    for raw in names:
        name = normalize_skill_name(raw)
        src = cfg.skills_path / name
        dst = cfg.disabled_path / name
        if src.is_dir() and (src / "SKILL.md").is_file():
            _move_skill_dir(src, dst)
            cfg.keep_skills = [s for s in cfg.keep_skills if normalize_skill_name(s) != name]
            disabled.append(name)
        elif dst.is_dir() and (dst / "SKILL.md").is_file():
            cfg.keep_skills = [s for s in cfg.keep_skills if normalize_skill_name(s) != name]
            disabled.append(name)
        else:
            not_found.append(name)
    return disabled, not_found


def restore_all(cfg: DetoxConfig) -> RestoreReport:
    report = RestoreReport()

    # 1. Move all disabled lark-* skills back to skills_dir.
    if cfg.disabled_path.exists():
        for entry in sorted(cfg.disabled_path.iterdir(), key=lambda p: p.name):
            if not is_lark_skill_dir(entry):
                continue
            target = cfg.skills_path / entry.name
            if not target.exists():
                _move_skill_dir(entry, target)
                report.re_enabled.append(entry.name)
            else:
                shutil.rmtree(entry)

    # 2. Restore original SKILL.md files and neutralized reference files from backup_dir.
    if cfg.backup_path.exists():
        for bak in sorted(cfg.backup_path.glob("*.SKILL.md.orig")):
            skill_name = bak.name.removesuffix(".SKILL.md.orig")
            target_md = cfg.skills_path / skill_name / "SKILL.md"
            if target_md.parent.is_dir():
                target_md.write_text(bak.read_text(encoding="utf-8"), encoding="utf-8")
                report.restored_files.append(skill_name)
                bak.unlink()

        files_root = cfg.backup_path / "files"
        if files_root.is_dir():
            for bak in sorted(files_root.rglob("*.orig")):
                rel_posix = bak.relative_to(files_root).as_posix().removesuffix(".orig")
                target_file = cfg.skills_path / rel_posix
                if target_file.parent.is_dir():
                    target_file.write_text(bak.read_text(encoding="utf-8"), encoding="utf-8")
                    report.restored_files.append(rel_posix)
                    bak.unlink()
            _prune_empty_dirs(files_root)

    # 3. Clean managed guardrail blocks across rule files (including legacy config/GEMINI.md).
    active_rules = target_rule_paths(cfg, include_existing_only=True)
    for rule_path in [*active_rules, *_legacy_rule_paths(cfg, active_rules)]:
        if _clean_rule_file(rule_path):
            report.rules_cleaned.append(rule_path)
    report.gemini_cleaned = bool(report.rules_cleaned)
    return report
