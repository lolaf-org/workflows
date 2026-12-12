#!/usr/bin/env python3
"""Stages the documentation of a project for Zensical, which runs no MkDocs hooks.

The project has its pages in docs/, an mkdocs.yml with at least site_name, site_description, repo_name and nav, and
docs-site/llms.md. mkdocs-common.yml completes its mkdocs.yml. The site of lolaf-org/<name> is https://<name>.lolaf.org/.

The markdown is written for GitHub, where a link resolves against the repository. The site holds only docs/, so the
staged copy rewrites a link leaving docs/ to its GitHub URL, and the root README becomes the home page. docs/README.md
is left out, since its index repeats the nav, and a link to it leads to the home page.

A page writes ${<name>.version} where a snippet needs the version to install: the staged copy puts the latest
release's there, from its git tag, or before the first release the one the root pom.xml prepares.

It also writes robots.txt, llms.txt (llmstxt.org) from docs-site/llms.md, whose list must name every page of the nav,
and llms-full.txt, every page in nav order with absolute links, so an agent gets the whole documentation in one fetch.

    stage.py [project directory, default the current one]

It writes target/docs-site in the project: run `zensical build --strict` or `zensical serve` there.
"""

import posixpath
import re
import shutil
import string
import subprocess
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import yaml

SHARED = Path(__file__).resolve().parent
BRANCH = "main"
HOME = "index.md"
LINK_TARGET = re.compile(r"\]\(([^)\s]+)")
LINK_OR_IMAGE_TARGET = re.compile(r'(\]\(|\bsrc=")([^)\s"]+)')
FENCE = re.compile(r"^\s*(```|~~~)")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
SITE_PAGE_BY_REPO_PATH = {"README.md": HOME, "docs/README.md": HOME}


class Site:

    def __init__(self, project):
        self.project = project
        self.staging = project / "target" / "docs-site"
        self.config = (project / "mkdocs.yml").read_text(encoding="utf-8")
        settings = yaml.safe_load(self.config)
        self.name = settings["repo_name"].split("/")[1]
        self.repo_url = f"https://github.com/{settings['repo_name']}"
        self.url = f"https://{self.name}.lolaf.org/"
        self.nav = list(nav_pages(settings["nav"]))

    def stage(self):
        if self.staging.exists():
            shutil.rmtree(self.staging)
        shutil.copytree(self.project / "docs", self.staging / "docs", ignore=shutil.ignore_patterns("README.md"))
        (self.staging / "mkdocs.yml").write_text("INHERIT: mkdocs-common.yml\n" + self.config, encoding="utf-8")
        self.stage_shared("mkdocs-common.yml", self.staging)
        self.stage_shared("robots.txt", self.staging / "docs")

        version = release_version(self.project)
        absolute_markdown_by_page = {}
        for page in self.pages():
            repo_path = "README.md" if page == HOME else "docs/" + page
            source = (self.project / repo_path).read_text(encoding="utf-8")
            markdown = rewrite_links(source.replace(f"${{{self.name}.version}}", version),
                                     lambda target: self.site_target(target, page, repo_path))
            (self.staging / "docs" / page).write_text(markdown, encoding="utf-8")
            absolute_markdown_by_page[page] = rewrite_links(markdown, lambda target: self.absolute_url(target, page))

        full = [f"Source: {self.absolute_url(page, '')}\n\n{absolute_markdown_by_page[page]}" for page in self.nav]
        (self.staging / "docs" / "llms-full.txt").write_text("\n\n---\n\n".join(full), encoding="utf-8")
        (self.staging / "docs" / "llms.txt").write_text(self.llms_txt(), encoding="utf-8")

    def stage_shared(self, name, directory):
        template = string.Template((SHARED / name).read_text(encoding="utf-8"))
        (directory / name).write_text(template.substitute(site_url=self.url, repo_url=self.repo_url), encoding="utf-8")

    def pages(self):
        docs = self.project / "docs"
        return [HOME, *(page.relative_to(docs).as_posix() for page in sorted(docs.rglob("*.md"))
                        if page.name != "README.md")]

    def llms_txt(self):
        llms = (self.project / "docs-site" / "llms.md").read_text(encoding="utf-8").rstrip()
        unlisted = [page for page in self.nav if page not in LINK_TARGET.findall(llms)]
        if unlisted:
            sys.exit(f"docs-site/llms.md lists no description for {', '.join(unlisted)}")
        llms = rewrite_links(llms, lambda target: self.absolute_url(target, ""))
        return (f"{llms}\n\n## Optional\n\n- [llms-full.txt]({self.url}llms-full.txt): every page above in one"
                " markdown file\n")

    def site_target(self, target, page, page_repo_path):
        if SCHEME.match(target) or target.startswith(("#", "/")):
            return target
        path, hash_mark, fragment = target.partition("#")
        repo_path = posixpath.normpath(posixpath.join(posixpath.dirname(page_repo_path), path))
        if repo_path.startswith(".."):
            return target
        if not (self.project / repo_path).exists():
            sys.exit(f"{page_repo_path} links to {target}, which does not exist")
        if repo_path in SITE_PAGE_BY_REPO_PATH:
            site_path = SITE_PAGE_BY_REPO_PATH[repo_path]
        elif repo_path.startswith("docs/"):
            site_path = repo_path[len("docs/"):]
        else:
            kind = "tree" if (self.project / repo_path).is_dir() else "blob"
            return f"{self.repo_url}/{kind}/{BRANCH}/{repo_path}{hash_mark}{fragment}"
        return posixpath.relpath(site_path, posixpath.dirname(page) or ".") + hash_mark + fragment

    def absolute_url(self, target, page):
        if SCHEME.match(target):
            return target
        path, hash_mark, fragment = target.partition("#")
        site_path = posixpath.normpath(posixpath.join(posixpath.dirname(page), path)) if path else page
        if site_path == HOME:
            return self.url + hash_mark + fragment
        if not site_path.endswith(".md"):
            return self.url + site_path + hash_mark + fragment
        return self.url + site_path.removesuffix(".md") + "/" + hash_mark + fragment


def nav_pages(nav):
    for entry in nav:
        target = next(iter(entry.values())) if isinstance(entry, dict) else entry
        if isinstance(target, list):
            yield from nav_pages(target)
        elif not SCHEME.match(target):
            yield target


def release_version(project):
    described = subprocess.run(["git", "describe", "--tags", "--abbrev=0", "--match", "v*"], cwd=project,
                               capture_output=True, text=True)
    if described.returncode == 0:
        return described.stdout.strip().removeprefix("v")
    pom = ElementTree.parse(project / "pom.xml")
    return pom.findtext("{http://maven.apache.org/POM/4.0.0}version").removesuffix("-SNAPSHOT")


def rewrite_links(markdown, rewrite):
    in_fence = False
    lines = markdown.split("\n")
    for i, line in enumerate(lines):
        if FENCE.match(line):
            in_fence = not in_fence
        elif not in_fence:
            lines[i] = LINK_OR_IMAGE_TARGET.sub(lambda match: match.group(1) + rewrite(match.group(2)), line)
    return "\n".join(lines)


if __name__ == "__main__":
    Site(Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()).stage()
