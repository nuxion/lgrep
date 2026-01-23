# Release Process

This document describes how to create a new release for lgrep-cli.

## Prerequisites

- [GitHub CLI](https://cli.github.com/) (`gh`) installed and authenticated
- Push access to the repository
- `PYPI_API_TOKEN` secret configured in GitHub (for PyPI publishing)

## Creating a New Release

### 1. Update Version

Edit `pyproject.toml` and update the version number:

```toml
[project]
name = "lgrep-cli"
version = "0.1.2"  # Update this
```

### 2. Commit Changes

```bash
git add pyproject.toml
git commit -m "chore: bump version to 0.1.2"
git push origin main
```

### 3. Create and Push Tag

```bash
git tag v0.1.2
git push origin v0.1.2
```

### 4. Create GitHub Release

Using GitHub CLI:

```bash
# With auto-generated release notes
gh release create v0.1.2 --generate-notes

# Or with custom title and notes
gh release create v0.1.2 --title "v0.1.2" --notes "Release notes here"

# Or create as draft first
gh release create v0.1.2 --draft --generate-notes
```

### 5. Monitor Build

The release triggers a GitHub Actions workflow that:

1. Builds binaries for Linux (x64) and macOS (Apple Silicon)
2. Uploads binaries to the GitHub release
3. Publishes the package to PyPI

Monitor progress at: https://github.com/nuxion/lgrep/actions

## Re-releasing (Fix a Failed Release)

If the release build fails:

```bash
# Delete the release and tag
gh release delete v0.1.2 --yes
git push origin --delete v0.1.2
git tag -d v0.1.2

# Fix the issue, commit, then recreate
git tag v0.1.2
git push origin v0.1.2
gh release create v0.1.2 --generate-notes
```

## Manual Workflow Trigger

You can manually trigger the build workflow without creating a release:

```bash
gh workflow run release.yml
```

Or from the GitHub Actions tab → "Build and Release" → "Run workflow"

## Local Binary Build (Testing)

To test the binary build locally:

```bash
./scripts/build-binary.sh
./dist/lgrep --version
```

## Setting Up PyPI Token

If `PYPI_API_TOKEN` is not configured:

1. Go to https://pypi.org/manage/account/token/
2. Create a new API token with scope "Entire account"
3. Go to https://github.com/nuxion/lgrep/settings/secrets/actions
4. Add secret `PYPI_API_TOKEN` with the token value

## Version Numbering

Follow [Semantic Versioning](https://semver.org/):

- **MAJOR** (1.0.0): Breaking changes
- **MINOR** (0.2.0): New features, backward compatible
- **PATCH** (0.1.1): Bug fixes, backward compatible
