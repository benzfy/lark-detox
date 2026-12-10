"""Core detox, toggle, backup, and restore operations for lark-cli skills."""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .config import DetoxConfig
from .templates import (
    DETOXED_LARK_DOC_SKILL,
    GEMINI_END_MARKER,
    GEMINI_RULE_BLOCK,
    GEMINI_START_MARKER,
    MANAGED_MARKER,
    SLIM_DESCRIPTIONS,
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
class ApplyReport:
    disabled: list[str] = field(default_factory=list)
    enabled: list[str] = field(default_factory=list)
    detoxed_doc: bool = False
    slimmed: list[str] = field(default_factory=list)
    gemini_updated: bool = False
    dry_run: bool = False


@dataclass
class RestoreReport:
    re_enabled: list[str] = field(default_factory=list)
    restored_files: list[str] = field(default_factory=list)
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


def _backup_if_unmanaged(cfg: DetoxConfig, skill_name: str, skill_md: Path, dry_run: bool) -> None:
    content = skill_md.read_text(encoding="utf-8")
    if is_managed_skill_md(content):
        return
    if dry_run:
        return
    cfg.backup_path.mkdir(parents=True, exist_ok=True)
    backup_file_path(cfg, skill_name).write_text(content, encoding="utf-8")


def _move_skill_dir(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.move(str(src), str(dst))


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


def _upsert_gemini_md(cfg: DetoxConfig, dry_run: bool) -> bool:
    path = cfg.gemini_md_path
    existing = path.read_text(encoding="utf-8") if path.exists() else ""

    pattern = re.compile(
        re.escape(GEMINI_START_MARKER) + r".*?" + re.escape(GEMINI_END_MARKER) + r"\n?",
        re.S,
    )
    if pattern.search(existing):
        updated = pattern.sub(GEMINI_RULE_BLOCK, existing, count=1)
    else:
        sep = "\n" if existing and not existing.endswith("\n") else ""
        blank = "\n" if existing.strip() else ""
        updated = f"{existing}{sep}{blank}{GEMINI_RULE_BLOCK}"

    if updated == existing:
        return False
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(updated, encoding="utf-8")
    return True


def _clean_gemini_md(cfg: DetoxConfig) -> bool:
    path = cfg.gemini_md_path
    if not path.exists():
        return False
    existing = path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"\n?" + re.escape(GEMINI_START_MARKER) + r".*?" + re.escape(GEMINI_END_MARKER) + r"\n?",
        re.S,
    )
    if not pattern.search(existing):
        return False
    cleaned = pattern.sub("\n", existing).strip()
    path.write_text((cleaned + "\n") if cleaned else "", encoding="utf-8")
    return True


def is_gemini_md_managed(cfg: DetoxConfig) -> bool:
    if not cfg.gemini_md_path.exists():
        return False
    text = cfg.gemini_md_path.read_text(encoding="utf-8")
    return GEMINI_START_MARKER in text and GEMINI_END_MARKER in text


def apply_detox(cfg: DetoxConfig, dry_run: bool = False) -> ApplyReport:
    report = ApplyReport(dry_run=dry_run)
    keep_set = {normalize_skill_name(s) for s in cfg.keep_skills}

    # 1. Disable non-whitelisted lark-* skills in skills_dir.
    if cfg.skills_path.exists():
        for entry in sorted(cfg.skills_path.iterdir(), key=lambda p: p.name):
            if not is_lark_skill_dir(entry):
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

    # 3. Detox lark-doc SKILL.md.
    lark_doc_md = cfg.skills_path / "lark-doc" / "SKILL.md"
    if cfg.detox_lark_doc and lark_doc_md.is_file():
        current = lark_doc_md.read_text(encoding="utf-8")
        if current != DETOXED_LARK_DOC_SKILL:
            _backup_if_unmanaged(cfg, "lark-doc", lark_doc_md, dry_run)
            report.detoxed_doc = True
            if not dry_run:
                lark_doc_md.write_text(DETOXED_LARK_DOC_SKILL, encoding="utf-8")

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

    # 5. Upsert GEMINI.md guardrail block.
    if cfg.manage_gemini_md:
        report.gemini_updated = _upsert_gemini_md(cfg, dry_run)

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

    # 2. Restore original SKILL.md files from backup_dir.
    if cfg.backup_path.exists():
        for bak in sorted(cfg.backup_path.glob("*.SKILL.md.orig")):
            skill_name = bak.name.removesuffix(".SKILL.md.orig")
            target_md = cfg.skills_path / skill_name / "SKILL.md"
            if target_md.parent.is_dir():
                target_md.write_text(bak.read_text(encoding="utf-8"), encoding="utf-8")
                report.restored_files.append(skill_name)
                bak.unlink()

    # 3. Clean GEMINI.md guardrail block.
    report.gemini_cleaned = _clean_gemini_md(cfg)
    return report
