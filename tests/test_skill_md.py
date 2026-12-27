"""SKILL.md frontmatter must be valid YAML with name and description, or skill installers reject it.
Run with `python3 tests/test_skill_md.py` (or pytest); needs PyYAML."""
import os
import yaml

SKILL_MD = os.path.join(os.path.dirname(__file__), "..", "skills", "doc-explainer", "SKILL.md")


def test_frontmatter():
    text = open(SKILL_MD, encoding="utf-8").read()
    assert text.startswith("---\n"), "SKILL.md must start with YAML frontmatter"
    meta = yaml.safe_load(text.split("---\n")[1])
    assert meta["name"] == "doc-explainer"
    assert isinstance(meta["description"], str) and 50 < len(meta["description"]) <= 1024


if __name__ == "__main__":
    test_frontmatter()
    print("ok")
