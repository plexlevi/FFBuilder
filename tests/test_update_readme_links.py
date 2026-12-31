from pathlib import Path

from tools.update_readme_links import update_readme_links


OLD_README = """# Test

<a href="https://github.com/plexlevi/FFBuilder/releases/download/v1.8.1-beta/FFBuilder-1.8.1-beta-windows-setup.exe">win</a>
<a href="https://github.com/plexlevi/FFBuilder/releases/download/v1.8.1-beta/FFBuilder-1.8.1-beta-macos.dmg">mac</a>
"""


def test_update_readme_links_rewrites_both_urls_and_is_idempotent(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text(OLD_README, encoding="utf-8")

    assert update_readme_links("v1.9.0", "plexlevi/FFBuilder", readme) is True
    text = readme.read_text(encoding="utf-8")
    assert (
        "https://github.com/plexlevi/FFBuilder/releases/download/v1.9.0/"
        "FFBuilder-1.9.0-windows-setup.exe"
    ) in text
    assert (
        "https://github.com/plexlevi/FFBuilder/releases/download/v1.9.0/"
        "FFBuilder-1.9.0-macos.dmg"
    ) in text
    assert "v1.8.1-beta" not in text

    assert update_readme_links("1.9.0", "plexlevi/FFBuilder", readme) is False


def test_update_readme_links_custom_repo_and_missing_readme(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text(OLD_README, encoding="utf-8")
    assert update_readme_links("v2.0.0-beta", "owner/repo", readme) is True
    text = readme.read_text(encoding="utf-8")
    assert "https://github.com/owner/repo/releases/download/v2.0.0-beta/FFBuilder-2.0.0-beta-macos.dmg" in text
    assert "https://github.com/owner/repo/releases/download/v2.0.0-beta/FFBuilder-2.0.0-beta-windows-setup.exe" in text
