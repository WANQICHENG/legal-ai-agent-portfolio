import unittest
from pathlib import Path

from app.skill.loader import load_skill_definition


class ConvertedClaudeLegalSkillsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.directory = (
            Path(__file__).parents[1]
            / "app"
            / "skill_definitions"
            / "claude_for_legal_zh"
        )
        cls.skill_paths = sorted(
            path
            for path in cls.directory.glob("*.md")
            if path.name not in {"MANIFEST.md", "SOURCE.md"}
        )

    def test_all_plugin_skills_are_converted_and_loadable(self) -> None:
        definitions = [
            load_skill_definition(path)
            for path in self.skill_paths
        ]

        self.assertEqual(len(definitions), 157)
        self.assertEqual(len({item.name for item in definitions}), 157)
        self.assertTrue(all(item.description for item in definitions))
        self.assertTrue(all(item.content for item in definitions))

    def test_conversion_includes_attribution_and_license(self) -> None:
        self.assertTrue((self.directory / "MANIFEST.md").is_file())
        self.assertTrue((self.directory / "SOURCE.md").is_file())
        self.assertTrue((self.directory / "LICENSE-APACHE-2.0.txt").is_file())

        sample = self.skill_paths[0].read_text(encoding="utf-8")
        self.assertIn("CSlawyer1985/claude-for-legal-ZH", sample)
        self.assertIn("Apache License 2.0", sample)
        self.assertIn("修改说明", sample)

    def test_converted_names_are_namespaced_by_plugin(self) -> None:
        for path in self.skill_paths:
            definition = load_skill_definition(path)
            plugin = path.name.split("__", maxsplit=1)[0]
            self.assertTrue(definition.name.startswith(f"{plugin}."))


if __name__ == "__main__":
    unittest.main()

