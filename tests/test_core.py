"""Unit tests for lark-detox core functionality."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from lark_detox.config import DetoxConfig
from lark_detox.core import (
    apply_detox,
    disable_skills,
    enable_skills,
    extract_frontmatter_description,
    is_gemini_md_managed,
    is_managed_skill_md,
    list_lark_skills,
    replace_frontmatter_description,
    restore_all,
)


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
        base = Path(self.tmp.name)
        self.skills_dir = base / "skills"
        self.disabled_dir = base / "skills-disabled"
        self.backup_dir = base / "backups"
        self.gemini_md = base / "GEMINI.md"
        self.skills_dir.mkdir()

        # Non-lark skill must never be touched.
        _make_skill(self.skills_dir, "obsidian", "Obsidian vault helper")
        # Kept lark skills.
        _make_skill(self.skills_dir, "lark-doc", "Official bloated lark-doc description")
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

        dry = apply_detox(self.cfg, dry_run=True)
        self.assertEqual(
            sorted(dry.disabled),
            ["lark-attendance", "lark-minutes", "lark-whiteboard-cli"],
        )
        self.assertEqual(sorted(dry.slimmed), ["lark-im", "lark-shared"])
        self.assertTrue((self.skills_dir / "lark-attendance").exists())

        report = apply_detox(self.cfg)
        self.assertEqual(
            sorted(report.disabled),
            ["lark-attendance", "lark-minutes", "lark-whiteboard-cli"],
        )
        self.assertTrue(report.detoxed_doc)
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
        self.assertEqual(report2.slimmed, [])
        self.assertFalse(report2.gemini_updated)

        # Simulate upstream `lark-cli update` reinstalling disabled skills + overwriting lark-doc.
        _make_skill(self.skills_dir, "lark-attendance", "Upstream v2 attendance")
        _make_skill(self.skills_dir, "lark-doc", "Upstream v2 bloated lark-doc")
        report3 = apply_detox(self.cfg)
        self.assertEqual(report3.disabled, ["lark-attendance"])
        self.assertTrue(report3.detoxed_doc)
        # Ensure no nested directory bug happened in disabled_dir.
        self.assertFalse((self.disabled_dir / "lark-attendance" / "lark-attendance").exists())

        # Restore everything cleanly.
        restored = restore_all(self.cfg)
        self.assertEqual(
            sorted(restored.re_enabled),
            ["lark-attendance", "lark-minutes", "lark-whiteboard-cli"],
        )
        self.assertIn("lark-doc", restored.restored_files)
        self.assertIn("lark-im", restored.restored_files)
        self.assertTrue(restored.gemini_cleaned)
        self.assertFalse(is_gemini_md_managed(self.cfg))
        self.assertIn("# My Personal Rules", self.gemini_md.read_text(encoding="utf-8"))
        # lark-doc backup was refreshed to v2 when upstream updated; lark-im matches orig_im.
        self.assertEqual((self.skills_dir / "lark-im" / "SKILL.md").read_text(encoding="utf-8"), orig_im)
        self.assertIn("Upstream v2 bloated lark-doc", (self.skills_dir / "lark-doc" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertNotEqual(orig_doc, "")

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
