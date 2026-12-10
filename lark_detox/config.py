"""Configuration loading and persistence for lark-detox."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .templates import DEFAULT_KEEP_SKILLS, DEFAULT_RULE_FILES

DEFAULT_GEMINI_MD = "~/.gemini/GEMINI.md"


def default_config_dir() -> Path:
    return Path.home() / ".config" / "lark-detox"


def default_config_path() -> Path:
    return default_config_dir() / "config.json"


@dataclass
class DetoxConfig:
    skills_dir: str = "~/.agents/skills"
    disabled_dir: str = "~/.agents/skills-disabled"
    backup_dir: str = "~/.config/lark-detox/backups"
    gemini_md: str = DEFAULT_GEMINI_MD
    rule_files: list[str] | None = None
    keep_skills: list[str] = field(default_factory=lambda: list(DEFAULT_KEEP_SKILLS))
    detox_lark_doc: bool = True
    slim_descriptions: bool = True
    manage_gemini_md: bool = True

    @property
    def skills_path(self) -> Path:
        return Path(self.skills_dir).expanduser()

    @property
    def disabled_path(self) -> Path:
        return Path(self.disabled_dir).expanduser()

    @property
    def backup_path(self) -> Path:
        return Path(self.backup_dir).expanduser()

    @property
    def gemini_md_path(self) -> Path:
        return Path(self.gemini_md).expanduser()

    @property
    def uses_default_rule_files(self) -> bool:
        return self.rule_files is None and self.gemini_md == DEFAULT_GEMINI_MD

    def resolved_rule_paths(self) -> list[Path]:
        """Return deduplicated rule file paths.

        When `rule_files` is omitted and `gemini_md` stays at its default, target
        the standard Gemini / Antigravity / Claude Code / Codex global rule files
        (callers only create entries whose parent directory already exists).
        An explicit `rule_files` list or custom `gemini_md` is respected verbatim.
        """
        raw_list = (
            list(DEFAULT_RULE_FILES)
            if self.uses_default_rule_files
            else (list(self.rule_files) if self.rule_files is not None else [self.gemini_md])
        )
        seen: set[Path] = set()
        result: list[Path] = []
        for item in raw_list:
            p = Path(item).expanduser()
            if p not in seen:
                seen.add(p)
                result.append(p)
        return result


def load_config(config_path: Path | None = None) -> DetoxConfig:
    path = config_path or default_config_path()
    if not path.exists():
        return DetoxConfig()
    raw = json.loads(path.read_text(encoding="utf-8"))
    defaults = asdict(DetoxConfig())
    merged = {**defaults, **{k: v for k, v in raw.items() if k in defaults}}
    return DetoxConfig(**merged)


def save_config(cfg: DetoxConfig, config_path: Path | None = None) -> Path:
    path = config_path or default_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(asdict(cfg), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path
