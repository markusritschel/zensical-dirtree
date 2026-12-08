"""Real Zensical builds of the example site: the integration the unit tests
cannot see (config-driven registration, nested rendering, error propagation)."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import pytest
from packaging.version import Version

pytest.importorskip("zensical")

EXAMPLE = Path(__file__).parent.parent / "example"


@pytest.fixture
def site(tmp_path):
    root = tmp_path / "example"
    shutil.copytree(EXAMPLE, root, ignore=shutil.ignore_patterns("site", ".cache"))
    return root


def build(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "zensical", "build", "--clean"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_example_builds(site):
    result = build(site)
    assert result.returncode == 0, result.stdout + result.stderr
    html = (site / "site" / "index.html").read_text()
    assert html.count('class="dirtree" data-dirtree') == 2
    # body_file content, rendered with the site's own highlighter settings.
    assert "create_app" in html
    assert 'class="language-python highlight"' in html
    # A relative link in `link:` is resolved like any page link.
    assert re.search(r'dirtree__more"><a href="reference/"', html)
    ids = re.findall(r'\sid="([^"]+)"', html)
    assert len(ids) == len(set(ids)), "duplicate ids on the page"
    search = (site / "site" / "search.json").read_text()
    assert "Per-machine overrides" in search
    # Assets come inlined, once per page, and stay out of the search index.
    assert html.count("<style>/* zensical-dirtree") == 1
    assert html.count("window.__dirtreeLoaded = true") == 1
    assert "__dirtreeLoaded" not in search
    reference = (site / "site" / "reference" / "index.html").read_text()
    assert "zensical-dirtree: layout" not in reference


def test_tree_loaded_from_file(site):
    result = build(site)
    assert result.returncode == 0, result.stdout + result.stderr
    html = (site / "site" / "from-file" / "index.html").read_text()
    assert 'aria-label="ocean-obs/"' in html
    # body_file inside the tree file, and a deep link from the page into it.
    assert "processing entry point" in html
    assert 'href="#dirtree-data-raw"' in html


def test_invalid_tree_fails_the_build(site):
    page = site / "docs" / "second.md"
    page.write_text(
        page.read_text()
        + "\n````dirtree\nnodes:\n  - label: a\n    icon: rocket\n````\n"
    )
    result = build(site)
    assert result.returncode != 0
    assert "unknown icon 'rocket'" in result.stdout + result.stderr


def test_superfences_missing_from_config(site):
    config = site / "zensical.toml"
    text = config.read_text()
    text = re.sub(
        r"\[project\.markdown_extensions\.pymdownx\.superfences\]\n.*\n", "", text
    )
    config.write_text(text)
    result = build(site)
    if Version(version("zensical")) >= Version("0.0.72"):
        # Zensical adds SuperFences itself when the config leaves it out.
        assert result.returncode == 0, result.stdout + result.stderr
        html = (site / "site" / "index.html").read_text()
        assert 'class="dirtree" data-dirtree' in html
    else:
        assert result.returncode != 0
        assert "needs pymdownx.superfences" in result.stdout + result.stderr
