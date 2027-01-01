"""Run with `python -m unittest discover -s docs-site -p '*_test.py'`."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from stage import Site

MKDOCS = """\
site_name: Sample
site_description: A sample project.
repo_name: lolaf-org/sample

plugins:
  redirects:
    redirect_maps:
      old.md: guide.md

nav:
  - Start:
      - Overview: index.md
      - guide.md
  - Nested: deep/page.md
  - API: https://javadoc.io/
"""
LLMS = """\
# Sample

- [Overview](index.md): what it is
- [Guide](guide.md): how to use it
- [Page](deep/page.md): a nested page
"""
README = """\
# Sample

<img src="docs/img/logo.png">

[Guide](docs/guide.md#use), [index](docs/README.md), [license](LICENSE.txt), [sources](src), [site](https://a.org/b.md)
"""
GUIDE = """\
# Guide

## Use

[Home](../README.md), [page](deep/page.md), [here](#use), ![logo](img/logo.png)

```
[kept](../README.md) ${sample.version}
```

```mermaid
flowchart LR
```
"""
POM = """\
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <parent><version>7</version></parent>
    <version>1.2.0-SNAPSHOT</version>
</project>
"""


class StageTest(unittest.TestCase):

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.project = Path(directory.name)
        for path, content in {
            "mkdocs.yml": MKDOCS, "docs-site/llms.md": LLMS, "README.md": README, "LICENSE.txt": "", "src/Main.java": "",
            "pom.xml": POM, "docs/README.md": "# Index\n", "docs/guide.md": GUIDE, "docs/img/logo.png": "",
            "docs/deep/page.md": "# Page\n\n[Guide](../guide.md), [license](../../LICENSE.txt)\n",
        }.items():
            self.write(path, content)

    def write(self, path, content):
        file = self.project / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")

    def staged(self, path):
        Site(self.project).stage()
        return (self.project / "target/docs-site" / path).read_text(encoding="utf-8")

    def git(self, *arguments):
        subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.org", *arguments],
                       cwd=self.project, check=True, capture_output=True)

    def test_the_readme_becomes_the_home_page(self):
        home = self.staged("docs/index.md")
        self.assertIn('<img src="img/logo.png">', home)
        self.assertIn("[Guide](guide.md#use), [index](index.md)", home)
        self.assertIn("[license](https://github.com/lolaf-org/sample/blob/main/LICENSE.txt)", home)
        self.assertIn("[sources](https://github.com/lolaf-org/sample/tree/main/src)", home)
        self.assertIn("[site](https://a.org/b.md)", home)
        self.assertFalse((self.project / "target/docs-site/docs/README.md").exists())

    def test_links_of_a_page(self):
        self.assertIn("[Home](index.md), [page](deep/page.md), [here](#use), ![logo](img/logo.png)",
                      self.staged("docs/guide.md"))

    def test_links_of_a_nested_page(self):
        self.assertIn("[Guide](../guide.md), [license](https://github.com/lolaf-org/sample/blob/main/LICENSE.txt)",
                      self.staged("docs/deep/page.md"))

    def test_links_in_code_are_kept(self):
        self.assertIn("[kept](../README.md)", self.staged("docs/guide.md"))

    def test_the_version_before_the_first_release_is_the_one_of_the_pom(self):
        self.assertIn("[kept](../README.md) 1.2.0\n", self.staged("docs/guide.md"))

    def test_the_version_is_the_latest_release(self):
        self.git("init")
        self.git("add", ".")
        self.git("commit", "-m", "Release")
        self.git("tag", "v1.1.0")
        self.assertIn("[kept](../README.md) 1.1.0\n", self.staged("docs/guide.md"))

    def test_llms_files(self):
        self.assertIn("- [Page](https://sample.lolaf.org/deep/page/): a nested page", self.staged("docs/llms.txt"))
        full = self.staged("docs/llms-full.txt")
        self.assertIn("Source: https://sample.lolaf.org/guide/\n\n# Guide", full)
        self.assertIn("[here](https://sample.lolaf.org/guide/#use)", full)
        self.assertIn("![logo](https://sample.lolaf.org/img/logo.png)", full)

    def test_robots_txt_names_the_sitemap(self):
        self.assertIn("Sitemap: https://sample.lolaf.org/sitemap.xml", self.staged("docs/robots.txt"))

    def test_a_link_to_nothing_fails(self):
        self.write("docs/guide.md", "[gone](../gone.md)\n")
        with self.assertRaisesRegex(SystemExit, "docs/guide.md links to ../gone.md"):
            Site(self.project).stage()

    def test_a_page_without_a_description_fails(self):
        self.write("docs-site/llms.md", LLMS.replace("(guide.md)", "(other.md)"))
        with self.assertRaisesRegex(SystemExit, "no description for guide.md"):
            Site(self.project).stage()

    def test_the_site_builds(self):
        Site(self.project).stage()
        staging = self.project / "target/docs-site"
        built = subprocess.run(["zensical", "build", "--strict"], cwd=staging, capture_output=True, text=True)
        self.assertEqual(0, built.returncode, built.stdout + built.stderr)
        home = (staging / "site/index.html").read_text(encoding="utf-8")
        self.assertIn('href="https://github.com/lolaf-org/sample/tags"', home)
        self.assertIn("https://sample.lolaf.org/", home)
        self.assertTrue((staging / "site/old/index.html").exists())
        self.assertIn('<pre class="mermaid">', (staging / "site/guide/index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
