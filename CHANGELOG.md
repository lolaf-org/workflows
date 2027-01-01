# Changelog

All notable changes to these workflows are recorded here, in the format of
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Tags follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). For a workflow, a breaking change is a removed or
renamed input or secret, or a changed check name.

## [2.2.0] - 2027-01-01

- `docs-site` draws the Mermaid diagrams of a page, which it showed as code.

## [2.1.0] - 2026-12-12

- `docs-site`, an action that builds a repository's documentation site and publishes it on GitHub Pages at
  `<repository>.lolaf.org`, from a caller run at each release or by hand ([`examples/docs.yml`](examples/docs.yml)).
  It replaces the script, theme and workflow that staffix and staffix-admin each carried.

## [2.0.0] - 2026-12-06

- **Breaking:** `maven-sonar.yml` no longer takes `project-key` and `organization`. The analysis goes to the
  project the repository's root pom names with its `sonar.organization` and `sonar.projectKey` properties, so
  add both there and remove the two inputs from the caller.

## [1.2.1] - 2026-12-03

- `maven-sonar.yml` passes `extra-maven-args` to the analysis too, not only to the build. Turning a profile off
  there left its modules in the analysis, which could fail with "Unable to determine structure of project".

## [1.2.0] - 2026-12-02

- `maven-sonar.yml`: builds a repository with its tests and sends the analysis, coverage included, to SonarCloud,
  from a caller run by hand ([`examples/sonar.yml`](examples/sonar.yml)). Takes the project key, and the
  `SONAR_TOKEN` secret.

## [1.1.1] - 2026-10-23

- `maven-build.yml` also resolves Maven plugins from the Central Portal's snapshot repository: 1.1.0 added it for
  dependencies only, so a build using another repository's `-SNAPSHOT` plugin still failed. The README's
  `settings.xml` snippet has the plugin repository too.

## [1.1.0] - 2026-10-23

- `maven-snapshot.yml`: publishes the branch's `-SNAPSHOT` to the Central Portal's snapshot repository, from a
  caller run by hand ([`examples/snapshot.yml`](examples/snapshot.yml)). It refuses a release version, and needs
  only the Central token, as snapshots are not signed.
- `maven-build.yml` resolves `-SNAPSHOT` dependencies from that repository, so a repository depending on another
  one's published snapshot builds without changing its poms. New input `central-snapshots`, on by default.

## [1.0.0] - 2026-09-16

First version, factored out of the copies ringos, betty and staffix each carried.

- `maven-build.yml`, `maven-release.yml` and `dependabot-auto-merge.yml`, as reusable workflows.
- `maven-release.yml` derives the project name and SCM URL from the calling repository, and refuses to run
  without both versions instead of letting maven-release-plugin guess the next snapshot.
- `dependabot-auto-merge.yml` leaves bumps of this repository for a human.
- `templates/dependabot-common.yml` and a weekly drift check against every consumer.

[2.2.0]: https://github.com/lolaf-org/workflows/releases/tag/v2.2.0
[2.1.0]: https://github.com/lolaf-org/workflows/releases/tag/v2.1.0
[2.0.0]: https://github.com/lolaf-org/workflows/releases/tag/v2.0.0
[1.2.1]: https://github.com/lolaf-org/workflows/releases/tag/v1.2.1
[1.2.0]: https://github.com/lolaf-org/workflows/releases/tag/v1.2.0
[1.1.1]: https://github.com/lolaf-org/workflows/releases/tag/v1.1.1
[1.1.0]: https://github.com/lolaf-org/workflows/releases/tag/v1.1.0
[1.0.0]: https://github.com/lolaf-org/workflows/releases/tag/v1.0.0
