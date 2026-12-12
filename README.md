# lolaf-org/workflows

The CI and release machinery shared by the lolaf-org Maven repositories:
[ringos](https://github.com/lolaf-org/ringos), [betty](https://github.com/lolaf-org/betty),
[replicos](https://github.com/lolaf-org/replicos), [primos](https://github.com/lolaf-org/primos),
[staffix](https://github.com/lolaf-org/staffix), [staffix-admin](https://github.com/lolaf-org/staffix-admin) and
[parent-pom](https://github.com/lolaf-org/parent-pom), the parent POM the others inherit. Each of them calls these
workflows rather than carrying its own copy.

| workflow | what it does |
|---|---|
| [`maven-build.yml`](.github/workflows/maven-build.yml) | `mvn clean install` on push and pull request; surefire reports on failure |
| [`maven-release.yml`](.github/workflows/maven-release.yml) | `release:prepare` + `release:perform` to the Central Portal, signed, then a GitHub Release from `CHANGELOG.md` |
| [`maven-snapshot.yml`](.github/workflows/maven-snapshot.yml) | run by hand: `deploy` of the branch's `-SNAPSHOT` to the Central Portal's snapshot repository, unsigned |
| [`maven-sonar.yml`](.github/workflows/maven-sonar.yml) | run by hand: `install` with the tests, then the analysis and its coverage to SonarCloud |
| [`dependabot-auto-merge.yml`](.github/workflows/dependabot-auto-merge.yml) | auto-merge for Dependabot's patch and minor updates, once the build passes |
| [`docs-site`](docs-site/action.yml) | an action: builds the documentation site and publishes it on GitHub Pages, at `<repository>.lolaf.org` |

The callers to copy are in [`examples/`](examples). Each is a few lines apart from `release.yml`'s dispatch
inputs, which GitHub gives no way to share.

## Using them

```yaml
jobs:
  build:
    uses: lolaf-org/workflows/.github/workflows/maven-build.yml@v1.0.0
```

**Pin an exact tag.** A floating `@v1` or `@main` would change a repository's release job without leaving any
trace in that repository. Dependabot's `github-actions` ecosystem bumps these references like any action's.

**Bumps of this repository are never auto-merged.** A bump pull request runs the new build workflow, but nothing on
a pull request runs the new release workflow. So a human dispatches the consumer's `release` workflow with
`dryRun` on the bump's branch, then merges.

**Tags are never moved.** A fix is a new patch version.

### The check name changes

A job that calls a reusable workflow reports its check as `<caller job> / <called job>`. A caller whose job is
`build` reports **`build / build`**, and that is the name branch protection must require. Switching a repository
over means changing its required check in the same step as the merge. Otherwise every later pull request,
Dependabot's included, waits forever on a `build` check that no longer reports.

## Inputs

### `maven-build.yml`

| input | default | |
|---|---|---|
| `java-version` | `21` | the JDK Maven runs on |
| `toolchain-jdks` | *empty* | extra JDKs for `maven-toolchains`, one per line; ringos passes `11`, `21`, `25` |
| `timeout-minutes` | `20` | job ceiling |
| `maven-args` | `-B -T 1C clean install` | everything after `mvn` |
| `central-snapshots` | `true` | resolve `-SNAPSHOT` dependencies from the Central Portal's snapshot repository too, where `maven-snapshot.yml` publishes them; releases still come from Maven Central only |

### `maven-release.yml`

| input | default | |
|---|---|---|
| `release-version` | *empty* | required unless `perform-only` |
| `development-version` | *empty* | required unless `perform-only`; never left to the plugin, which would guess `x.y.(z+1)-SNAPSHOT` |
| `dry-run` | `false` | `release:prepare -DdryRun`, no commit, tag, push or upload |
| `perform-only` | `false` | recovery: deploy an existing `tag` whose `perform` failed |
| `tag` | *empty* | with `perform-only` |
| `java-version`, `toolchain-jdks` | as above | |
| `timeout-minutes` | `45` | `prepare` and `perform` each run a full build |

Secrets, all required, passed with `secrets: inherit`:

| secret | |
|---|---|
| `CI_GITHUB_TOKEN` | a fine-grained PAT with `Contents: read/write`, owned by a repository admin. `release:prepare` pushes to a protected `main` whose required check cannot have run on the release commit, so the push only lands because the pusher is an admin and `enforce_admins` is off. A `GITHUB_TOKEN`, an App token and a deploy key are all refused. This can only be proven by a real push. |
| `GPG_PRIVATE_KEY`, `GPG_PASSPHRASE` | the signing subkey, never the certify-only primary |
| `GPG_KEYNAME` | the **primary** key id, so that gpg picks whichever signing subkey is currently valid |
| `CENTRAL_TOKEN_USERNAME`, `CENTRAL_TOKEN_PASSWORD` | the Central Portal user token |

The calling repository must already carry the release setup this workflow drives. Inheriting
[`org.lolaf:lolaf-parent`](https://github.com/lolaf-org/parent-pom) brings it; the full list is at the top of
[`maven-release.yml`](.github/workflows/maven-release.yml).

### `maven-snapshot.yml`

Publishing a snapshot is a decision: the caller is a `workflow_dispatch` workflow, run from the branch to publish
when another repository needs what it has ([`examples/snapshot.yml`](examples/snapshot.yml)). It refuses a
version that is not a `-SNAPSHOT`, so it cannot publish a release by mistake.

| input | default | |
|---|---|---|
| `skip-tests` | `false` | deploy with `-DskipTests`, when CI already passed on that commit |
| `extra-maven-args` | *empty* | added to `-B -P release deploy -Dgpg.skip`, e.g. `-T1C` or a profile to turn off |
| `java-version`, `toolchain-jdks` | as above | |
| `timeout-minutes` | `45` | a full build unless `skip-tests` |

Secrets `CENTRAL_TOKEN_USERNAME` and `CENTRAL_TOKEN_PASSWORD`, as for a release; nothing to sign, since Central
neither validates nor requires signatures on snapshots. SNAPSHOTs must be enabled for the namespace in the Central
Portal, and the `release` profile's `excludeArtifacts` keep those modules out of snapshots as well. Central deletes
snapshots after 90 days: a consumer whose snapshot is older needs it published again.

A repository building through `maven-build.yml` resolves them with no change to its poms. To do the same
locally, add to `~/.m2/settings.xml`:

```xml
<profiles>
  <profile>
    <id>central-portal-snapshots</id>
    <repositories>
      <repository>
        <id>central-portal-snapshots</id>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
        <releases><enabled>false</enabled></releases>
        <snapshots><enabled>true</enabled></snapshots>
      </repository>
    </repositories>
    <pluginRepositories>
      <pluginRepository>
        <id>central-portal-snapshots</id>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
        <releases><enabled>false</enabled></releases>
        <snapshots><enabled>true</enabled></snapshots>
      </pluginRepository>
    </pluginRepositories>
  </profile>
</profiles>
<activeProfiles>
  <activeProfile>central-portal-snapshots</activeProfile>
</activeProfiles>
```

### `maven-sonar.yml`

Run by hand from a `workflow_dispatch` caller ([`examples/sonar.yml`](examples/sonar.yml)), on the branch to
analyse. It runs `mvn -B clean install` with the tests, then
`mvn -B org.sonarsource.scanner.maven:sonar-maven-plugin:sonar`. The analysis goes to the project the root pom
names in its properties, `sonar.organization` and `sonar.projectKey`.

| input | default | |
|---|---|---|
| `extra-maven-args` | *empty* | added to the build and to the analysis, e.g. `-T1C` or a profile to turn off |
| `java-version`, `toolchain-jdks`, `central-snapshots` | as above | |
| `timeout-minutes` | `45` | a full build with its tests |

Secret `SONAR_TOKEN`, a SonarCloud token allowed to analyse the project. Automatic Analysis must be off for the
project, as SonarCloud refuses an analysis sent from CI while it is on. Coverage shows only when the build writes a
JaCoCo XML report and `sonar.coverage.jacoco.xmlReportPaths` points at it.

### `dependabot-auto-merge.yml`

No inputs. The calling job grants `contents: write` and `pull-requests: write`, and the repository needs
*Allow auto-merge* turned on.

### `docs-site`

Publishes a repository's `docs/`, with its README as the home page, at `https://<repository>.lolaf.org/`. Run it at
each release and by hand ([`examples/docs.yml`](examples/docs.yml)).

| input | default | |
|---|---|---|
| `ref` | *empty* | the ref to build, such as the release tag; the one the workflow runs on when empty |

The repository holds only what is its own:

- **`mkdocs.yml`**, with the four settings below. [`mkdocs-common.yml`](docs-site/mkdocs-common.yml) has the others, and
  one set here wins over it.
- **`docs-site/llms.md`**, from which `llms.txt` is made: a title, a few lines on the project, and a link to each page
  of the menu with the question it answers. The build fails if a page is missing.

```yaml
site_name: Ringos
site_description: One sentence, for search engines.
repo_name: lolaf-org/ringos

nav:
  - Getting started:
      - Overview: index.md
      - getting-started.md
```

Write the pages for GitHub: links are rewritten for the site, and one to a file that does not exist fails the build.
`${ringos.version}` becomes the latest released version, or before the first release the one in the root `pom.xml`.

To see the site locally, from the repository:

```bash
pip install -r ../workflows/docs-site/requirements.txt
python3 ../workflows/docs-site/stage.py && cd target/docs-site && zensical serve
```

For a new site, once:

1. Add a DNS `CNAME` record from `<repository>.lolaf.org` to `lolaf-org.github.io`.
2. In the repository's settings, under *Pages*, choose *GitHub Actions* as the source and set the custom domain. Then
   turn on *Enforce HTTPS*, once GitHub has the certificate.
3. Add the site to the sitemap of `www.lolaf.org`.

## `dependabot.yml`

It cannot be imported, so each repository keeps its own.
[`templates/dependabot-common.yml`](templates/dependabot-common.yml) is the part they share, and
[`dependabot drift`](.github/workflows/dependabot-drift.yml) checks weekly that every repository's file still
contains all of it. What a repository adds beyond it, such as a group or a held dependency, is its own.

The template groups nothing: the plugin and test library versions are in `lolaf-parent`, whose own
`dependabot.yml` groups them.

To check a file locally:

```bash
python3 scripts/dependabot-drift.py --file ../ringos/.github/dependabot.yml
```

To change the shared part, **add** to the consumers first and then to the template. **Remove** from the template
first, then from the consumers.

## License

[Apache License 2.0](LICENSE.txt)
