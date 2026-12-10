"""Unit tests for lark-detox core functionality."""

from __future__ import annotations

import argparse
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lark_detox.cli import cmd_update
from lark_detox.config import DetoxConfig
from lark_detox.core import (
    apply_detox,
    disable_skills,
    enable_skills,
    extract_frontmatter_description,
    inspect_agent_skill_symlinks,
    is_gemini_md_managed,
    is_managed_skill_md,
    is_rule_file_managed,
    lark_doc_workflow_state,
    list_lark_skills,
    replace_frontmatter_description,
    restore_all,
)
from lark_detox.templates import LARK_DOC_WORKFLOW_RELPATH


def _make_skill(root: Path, name: str, description: str, multiline: bool = False) -> Path:
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    if multiline:
        content = f"---\nname: {name}\ndescription: >\n  {description}\nmetadata:\n  bins: [lark-cli]\n---\n\n# {name}\nbody\n"
    else:
        content = f'---\nname: {name}\ndescription: "{description}"\n---\n\n# {name}\nbody\n'
    (d / "SKILL.md").write_text(content, encoding="utf-8")
    return d


class LarkDetoxCoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.skills_dir = self.base / "skills"
        self.disabled_dir = self.base / "skills-disabled"
        self.backup_dir = self.base / "backups"
        self.gemini_md = self.base / "GEMINI.md"
        self.skills_dir.mkdir()

        # Non-lark skill must never be touched.
        _make_skill(self.skills_dir, "obsidian", "Obsidian vault helper")
        # Kept lark skills, including official authoring workflow reference.
        doc_dir = _make_skill(self.skills_dir, "lark-doc", "Official bloated lark-doc description")
        refs = doc_dir / "references"
        refs.mkdir()
        (refs / "lark-doc-create-workflow.md").write_text("# Official Authoring Workflow\n", encoding="utf-8")
        _make_skill(self.skills_dir, "lark-im", "Very long IM description " * 20, multiline=True)
        _make_skill(self.skills_dir, "lark-shared", "Shared auth guide")
        # Disabled lark skills.
        _make_skill(self.skills_dir, "lark-attendance", "Attendance check")
        _make_skill(self.skills_dir, "lark-minutes", "Compat stub")
        _make_skill(self.skills_dir, "lark-whiteboard-cli", "Whiteboard layout DSL", multiline=True)

        self.gemini_md.write_text("# My Personal Rules\n\nKeep code clean.\n", encoding="utf-8")
        self.cfg = DetoxConfig(
            skills_dir=str(self.skills_dir),
            disabled_dir=str(self.disabled_dir),
            backup_dir=str(self.backup_dir),
            gemini_md=str(self.gemini_md),
            keep_skills=["lark-doc", "lark-im", "lark-shared"],
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_frontmatter_multiline_replace(self) -> None:
        raw = "---\nname: lark-im\ndescription: >\n  line 1\n  line 2\nversion: 1.0\n---\n\n# Body\n"
        self.assertEqual(extract_frontmatter_description(raw), "line 1 line 2")
        updated = replace_frontmatter_description(raw, "Short IM desc")
        self.assertEqual(extract_frontmatter_description(updated), "Short IM desc")
        self.assertIn("version: 1.0", updated)
        self.assertTrue(is_managed_skill_md(updated))

    def test_apply_idempotent_and_restore(self) -> None:
        orig_doc = (self.skills_dir / "lark-doc" / "SKILL.md").read_text(encoding="utf-8")
        orig_im = (self.skills_dir / "lark-im" / "SKILL.md").read_text(encoding="utf-8")
        workflow_path = self.skills_dir / LARK_DOC_WORKFLOW_RELPATH
        orig_wf = workflow_path.read_text(encoding="utf-8")

        dry = apply_detox(self.cfg, dry_run=True)
        self.assertEqual(
            sorted(dry.disabled),
            ["lark-attendance", "lark-minutes", "lark-whiteboard-cli"],
        )
        self.assertTrue(dry.detoxed_doc)
        self.assertTrue(dry.detoxed_workflow)
        self.assertEqual(sorted(dry.slimmed), ["lark-im", "lark-shared"])
        self.assertTrue((self.skills_dir / "lark-attendance").exists())
        self.assertEqual(workflow_path.read_text(encoding="utf-8"), orig_wf)

        report = apply_detox(self.cfg)
        self.assertEqual(
            sorted(report.disabled),
            ["lark-attendance", "lark-minutes", "lark-whiteboard-cli"],
        )
        self.assertTrue(report.detoxed_doc)
        self.assertTrue(report.detoxed_workflow)
        self.assertEqual(lark_doc_workflow_state(self.cfg), "detoxed")
        self.assertIn("lark-im", report.slimmed)
        self.assertTrue(report.gemini_updated)

        # Non-lark skill untouched.
        self.assertTrue((self.skills_dir / "obsidian" / "SKILL.md").is_file())
        self.assertTrue(is_gemini_md_managed(self.cfg))
        self.assertIn("# My Personal Rules", self.gemini_md.read_text(encoding="utf-8"))

        # Second apply is idempotent and does not corrupt original backups.
        report2 = apply_detox(self.cfg)
        self.assertEqual(report2.disabled, [])
        self.assertFalse(report2.detoxed_doc)
        self.assertFalse(report2.detoxed_workflow)
        self.assertEqual(report2.slimmed, [])
        self.assertFalse(report2.gemini_updated)

        # Simulate upstream `lark-cli update` reinstalling disabled skills + overwriting lark-doc & workflow.
        _make_skill(self.skills_dir, "lark-attendance", "Upstream v2 attendance")
        _make_skill(self.skills_dir, "lark-doc", "Upstream v2 bloated lark-doc")
        workflow_path.write_text("# Official Authoring Workflow v2\n", encoding="utf-8")
        report3 = apply_detox(self.cfg)
        self.assertEqual(report3.disabled, ["lark-attendance"])
        self.assertTrue(report3.detoxed_doc)
        self.assertTrue(report3.detoxed_workflow)
        self.assertFalse((self.disabled_dir / "lark-attendance" / "lark-attendance").exists())

        # Restore everything cleanly.
        restored = restore_all(self.cfg)
        self.assertEqual(
            sorted(restored.re_enabled),
            ["lark-attendance", "lark-minutes", "lark-whiteboard-cli"],
        )
        self.assertIn("lark-doc", restored.restored_files)
        self.assertIn("lark-im", restored.restored_files)
        self.assertIn(LARK_DOC_WORKFLOW_RELPATH, restored.restored_files)
        self.assertTrue(restored.gemini_cleaned)
        self.assertFalse(is_gemini_md_managed(self.cfg))
        self.assertIn("# My Personal Rules", self.gemini_md.read_text(encoding="utf-8"))
        self.assertEqual((self.skills_dir / "lark-im" / "SKILL.md").read_text(encoding="utf-8"), orig_im)
        self.assertIn("Upstream v2 bloated lark-doc", (self.skills_dir / "lark-doc" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(workflow_path.read_text(encoding="utf-8"), "# Official Authoring Workflow v2\n")
        self.assertFalse((self.backup_dir / "files").exists())
        self.assertNotEqual(orig_doc, "")

    def test_multi_rule_files_and_unlink_empty_on_restore(self) -> None:
        claude_md = self.base / "claude" / "CLAUDE.md"
        codex_md = self.base / "codex" / "AGENTS.md"
        claude_md.parent.mkdir()
        codex_md.parent.mkdir()
        codex_md.write_text("# Codex rules\n", encoding="utf-8")

        cfg = DetoxConfig(
            skills_dir=str(self.skills_dir),
            disabled_dir=str(self.disabled_dir),
            backup_dir=str(self.backup_dir),
            rule_files=[str(claude_md), str(codex_md)],
            keep_skills=["lark-doc", "lark-im", "lark-shared"],
        )
        report = apply_detox(cfg)
        self.assertEqual(report.rules_updated, [claude_md, codex_md])
        self.assertTrue(is_rule_file_managed(claude_md))
        self.assertTrue(is_rule_file_managed(codex_md))

        restored = restore_all(cfg)
        self.assertEqual(restored.rules_cleaned, [claude_md, codex_md])
        # Newly created rule file is deleted instead of left 0-byte.
        self.assertFalse(claude_md.exists())
        self.assertEqual(codex_md.read_text(encoding="utf-8"), "# Codex rules\n")

    def test_suite_layout_skill_is_skipped(self) -> None:
        _make_skill(self.skills_dir, "lark-suite", "Combined suite skill")
        report = apply_detox(self.cfg)
        self.assertEqual(report.skipped, ["lark-suite"])
        self.assertTrue((self.skills_dir / "lark-suite" / "SKILL.md").is_file())

    def test_symlink_inspection_classifies_disabled_vs_broken(self) -> None:
        agent_skills = self.base / "agent-skills"
        agent_skills.mkdir()
        (agent_skills / "lark-attendance").symlink_to(self.skills_dir / "lark-attendance")
        (agent_skills / "lark-doc").symlink_to(self.skills_dir / "lark-doc")
        (agent_skills / "lark-ghost").symlink_to(self.base / "missing-target")

        apply_detox(self.cfg)
        summaries = inspect_agent_skill_symlinks(self.cfg, [str(agent_skills)])
        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0].disabled_links, 1)
        self.assertEqual(summaries[0].broken_links, ["lark-ghost"])

    def test_cmd_update_missing_binary(self) -> None:
        args = argparse.Namespace(force=False, config=None)
        with mock.patch("lark_detox.cli.subprocess.run", side_effect=FileNotFoundError):
            rc = cmd_update(self.cfg, args)
        self.assertEqual(rc, 127)

    def test_env_agent_homes_are_discovered(self) -> None:
        gemini_home = self.base / "custom-gemini"
        (gemini_home / "config" / "skills").mkdir(parents=True)
        (gemini_home / "config" / "skills" / "lark-attendance").symlink_to(
            self.skills_dir / "lark-attendance"
        )
        claude_dir = self.base / "custom-claude"
        claude_dir.mkdir()
        codex_home = self.base / "custom-codex"
        codex_home.mkdir()
        empty_home = self.base / "empty-home"
        empty_home.mkdir()

        cfg = DetoxConfig(
            skills_dir=str(self.skills_dir),
            disabled_dir=str(self.disabled_dir),
            backup_dir=str(self.backup_dir),
            keep_skills=["lark-doc", "lark-im", "lark-shared"],
        )
        env = {
            "HOME": str(empty_home),
            "GEMINI_HOME": str(gemini_home),
            "CLAUDE_CONFIG_DIR": str(claude_dir),
            "CODEX_HOME": str(codex_home),
        }
        legacy_cfg_md = gemini_home / "config" / "GEMINI.md"
        legacy_cfg_md.write_text(
            "<!-- lark-detox:start -->\nold block\n<!-- lark-detox:end -->\n",
            encoding="utf-8",
        )
        with mock.patch.dict("os.environ", env, clear=False):
            dry = apply_detox(cfg, dry_run=True)
            self.assertEqual(dry.rules_cleaned, [legacy_cfg_md])
            self.assertTrue(legacy_cfg_md.exists())

            report = apply_detox(cfg)
            self.assertEqual(
                set(report.rules_updated),
                {
                    gemini_home / "GEMINI.md",
                    claude_dir / "CLAUDE.md",
                    codex_home / "AGENTS.md",
                },
            )
            self.assertEqual(report.rules_cleaned, [legacy_cfg_md])
            self.assertFalse(legacy_cfg_md.exists())
            summaries = inspect_agent_skill_symlinks(cfg)
            self.assertEqual(len(summaries), 1)
            self.assertEqual(summaries[0].directory, gemini_home / "config" / "skills")
            self.assertEqual(summaries[0].disabled_links, 1)

    def test_enable_disable_short_names(self) -> None:
        apply_detox(self.cfg)
        enabled, missing = enable_skills(self.cfg, ["attendance"])
        self.assertEqual(enabled, ["lark-attendance"])
        self.assertEqual(missing, [])
        self.assertIn("lark-attendance", self.cfg.keep_skills)

        skills = {s.name: s.enabled for s in list_lark_skills(self.cfg)}
        self.assertTrue(skills["lark-attendance"])

        disabled, missing2 = disable_skills(self.cfg, ["im"])
        self.assertEqual(disabled, ["lark-im"])
        self.assertEqual(missing2, [])
        self.assertNotIn("lark-im", self.cfg.keep_skills)


if __name__ == "__main__":
    unittest.main()
