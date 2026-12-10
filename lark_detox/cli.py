"""Command-line interface for lark-detox."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .config import DetoxConfig, default_config_path, load_config, save_config
from .core import (
    apply_detox,
    backup_file_path,
    count_all_enabled_skills,
    disable_skills,
    enable_skills,
    extract_frontmatter_description,
    is_gemini_md_managed,
    list_lark_skills,
    restore_all,
)


def _original_desc_chars(cfg: DetoxConfig, skills) -> int:
    total = 0
    for s in skills:
        bak = backup_file_path(cfg, s.name)
        if bak.is_file():
            total += len(extract_frontmatter_description(bak.read_text(encoding="utf-8")))
        else:
            total += len(s.description)
    return total


def cmd_status(cfg: DetoxConfig, args: argparse.Namespace) -> int:
    skills = list_lark_skills(cfg)
    enabled = [s for s in skills if s.enabled]
    disabled = [s for s in skills if not s.enabled]

    active_chars = sum(len(s.description) for s in enabled)
    orig_chars = _original_desc_chars(cfg, skills)
    saved_pct = ((orig_chars - active_chars) / orig_chars * 100) if orig_chars else 0.0

    lark_doc = next((s for s in skills if s.name == "lark-doc"), None)
    doc_state = "missing"
    if lark_doc:
        doc_state = "detoxed" if lark_doc.managed else "official (untouched)"

    if args.json:
        payload = {
            "skills_dir": str(cfg.skills_path),
            "disabled_dir": str(cfg.disabled_path),
            "total_enabled_all_skills": count_all_enabled_skills(cfg),
            "lark_enabled": [s.name for s in enabled],
            "lark_disabled": [s.name for s in disabled],
            "lark_doc_state": doc_state,
            "gemini_md_guardrail": is_gemini_md_managed(cfg),
            "description_chars_active": active_chars,
            "description_chars_original": orig_chars,
            "description_chars_saved_pct": round(saved_pct, 1),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(f"lark-detox v{__version__}")
    print(f"Skills dir    : {cfg.skills_path} (total active skills: {count_all_enabled_skills(cfg)})")
    print(f"Disabled dir  : {cfg.disabled_path}")
    print(f"lark-doc      : {doc_state}")
    print(f"GEMINI.md rule: {'active' if is_gemini_md_managed(cfg) else 'off'} ({cfg.gemini_md_path})")
    print(
        f"Prompt noise  : {active_chars} chars active / {orig_chars} chars original "
        f"(-{saved_pct:.1f}%)"
    )
    print()
    print(f"Enabled lark-* skills ({len(enabled)}):")
    for s in enabled:
        tag = " [detoxed]" if s.name == "lark-doc" and s.managed else (" [slim]" if s.managed else "")
        print(f"  + {s.name:<30s} ({len(s.description):3d} chars){tag}")
    print()
    print(f"Disabled lark-* skills ({len(disabled)}):")
    if not disabled:
        print("  (none)")
    else:
        for s in disabled:
            print(f"  - {s.name:<30s} ({len(s.description):3d} chars)")
    return 0


def cmd_apply(cfg: DetoxConfig, args: argparse.Namespace) -> int:
    report = apply_detox(cfg, dry_run=args.dry_run)
    if not args.dry_run:
        save_config(cfg, args.config)

    prefix = "[dry-run] " if args.dry_run else ""
    print(f"{prefix}Disabled ({len(report.disabled)}): {', '.join(report.disabled) or '(none)'}")
    print(f"{prefix}Re-enabled ({len(report.enabled)}): {', '.join(report.enabled) or '(none)'}")
    print(f"{prefix}lark-doc detoxed: {'yes' if report.detoxed_doc else 'already clean / skipped'}")
    print(f"{prefix}Slimmed descriptions ({len(report.slimmed)}): {', '.join(report.slimmed) or '(none)'}")
    print(f"{prefix}GEMINI.md guardrail: {'updated' if report.gemini_updated else 'unchanged'}")
    return 0


def cmd_enable(cfg: DetoxConfig, args: argparse.Namespace) -> int:
    enabled, not_found = enable_skills(cfg, args.skills)
    save_config(cfg, args.config)
    if enabled:
        print(f"Enabled: {', '.join(enabled)}")
    if not_found:
        print(f"Not found: {', '.join(not_found)}", file=sys.stderr)
        return 1
    return 0


def cmd_disable(cfg: DetoxConfig, args: argparse.Namespace) -> int:
    disabled, not_found = disable_skills(cfg, args.skills)
    save_config(cfg, args.config)
    if disabled:
        print(f"Disabled: {', '.join(disabled)}")
    if not_found:
        print(f"Not found: {', '.join(not_found)}", file=sys.stderr)
        return 1
    return 0


def cmd_restore(cfg: DetoxConfig, _args: argparse.Namespace) -> int:
    report = restore_all(cfg)
    print(f"Re-enabled ({len(report.re_enabled)}): {', '.join(report.re_enabled) or '(none)'}")
    print(f"Restored SKILL.md ({len(report.restored_files)}): {', '.join(report.restored_files) or '(none)'}")
    print(f"Cleaned GEMINI.md guardrail: {'yes' if report.gemini_cleaned else 'none found'}")
    return 0


def cmd_update(cfg: DetoxConfig, args: argparse.Namespace) -> int:
    print("Running `lark-cli update`...")
    proc = subprocess.run(["lark-cli", "update"], check=False)
    if proc.returncode != 0 and not args.force:
        print(
            f"`lark-cli update` exited with code {proc.returncode}. "
            "Skipping re-detox (pass --force to apply anyway).",
            file=sys.stderr,
        )
        return proc.returncode
    print("\nRe-applying lark-detox...")
    apply_args = argparse.Namespace(dry_run=False, config=args.config)
    return cmd_apply(cfg, apply_args)


def cmd_config(cfg: DetoxConfig, args: argparse.Namespace) -> int:
    path = args.config or default_config_path()
    if args.reset:
        cfg = DetoxConfig()
        save_config(cfg, path)
        print(f"Reset config to defaults at {path}")
        return 0
    if args.path:
        print(path)
        return 0
    print(f"# {path}")
    print(json.dumps(asdict(cfg), ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lark-detox",
        description="Trim noisy lark-cli skills and detox lark-doc's bureaucratic workflow.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to config.json (default: ~/.config/lark-detox/config.json)",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Show enabled/disabled lark-* skills and prompt savings")
    p_status.add_argument("--json", action="store_true", help="Output JSON")
    p_status.set_defaults(func=cmd_status)

    p_apply = sub.add_parser("apply", help="Apply whitelist, detox lark-doc, and slim descriptions")
    p_apply.add_argument("--dry-run", action="store_true", help="Preview changes without modifying files")
    p_apply.set_defaults(func=cmd_apply)

    p_enable = sub.add_parser("enable", help="Enable one or more lark-* skills (accepts short names like 'wiki')")
    p_enable.add_argument("skills", nargs="+", help="Skill name(s) to enable")
    p_enable.set_defaults(func=cmd_enable)

    p_disable = sub.add_parser("disable", help="Disable one or more lark-* skills (accepts short names like 'sheets')")
    p_disable.add_argument("skills", nargs="+", help="Skill name(s) to disable")
    p_disable.set_defaults(func=cmd_disable)

    p_restore = sub.add_parser("restore", help="Restore all disabled skills, original SKILL.md files, and GEMINI.md")
    p_restore.set_defaults(func=cmd_restore)

    p_update = sub.add_parser("update", help="Run `lark-cli update` and automatically re-apply detox")
    p_update.add_argument("--force", action="store_true", help="Re-apply detox even if lark-cli update fails")
    p_update.set_defaults(func=cmd_update)

    p_config = sub.add_parser("config", help="Show or reset lark-detox configuration")
    p_config.add_argument("--path", action="store_true", help="Print config file path only")
    p_config.add_argument("--reset", action="store_true", help="Reset config to defaults")
    p_config.set_defaults(func=cmd_config)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    return args.func(cfg, args)


if __name__ == "__main__":
    raise SystemExit(main())
