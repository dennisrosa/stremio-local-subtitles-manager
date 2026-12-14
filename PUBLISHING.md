# Publishing to PyPI

The package is published as **`slsm`**. The PyPI page is:

`https://pypi.org/project/slsm/`

## One-time setup (Trusted Publishing, recommended)

No API token is stored in the repository. PyPI trusts this GitHub repository
through OpenID Connect.

Packaging metadata is declared in `pyproject.toml` (PEP 621). The version is
dynamic and comes from `slsm/version.py`.

1. Open <https://pypi.org/manage/account/publishing/>.
2. Add a **pending publisher** (the project does not exist yet):
   - PyPI project name: `slsm`
   - Owner: `dennisrosa`
   - Repository name: `stremio-local-subtitles-manager`
   - Workflow name: `publish.yml`
   - Environment name: `pypi`
3. On GitHub, create an environment named `pypi` (optional: require approval).
4. The workflow `.github/workflows/publish.yml` publishes on a GitHub release
   or when run manually from the Actions tab.

After the first upload, the pending publisher becomes the project publisher.

## Releasing a version

1. Bump `slsm/version.py`.
2. Update `manifest.json` and `pages/manifest.json` to the same version.
   `tests/test_publishing.py` and `tests/test_server.py` fail if they differ.
3. Commit and push.
4. Create a GitHub release with a tag such as `v1.0.1` (the tag must match the
   package version; the workflow checks this).
5. The workflow runs the tests, builds the sdist and wheel, validates them with
   `twine check`, and uploads to PyPI.

PyPI versions are immutable. Never reuse a version number.

## Manual publishing (token alternative)

Build and validate locally:

```powershell
Remove-Item -Recurse -Force dist -ErrorAction SilentlyContinue
python -m build
python -m twine check dist/*
```

### TestPyPI first (separate account and token)

```powershell
python -m twine upload --repository testpypi dist/*
pip install -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ slsm
```

### PyPI

```powershell
$env:TWINE_USERNAME = "__token__"
$env:TWINE_PASSWORD = "pypi-..."
python -m twine upload dist/*
```

## Token scopes

- A token scoped to **another project** cannot publish `slsm`.
- An **account-scoped** token ("All projects") can perform the first upload.
- After `slsm` exists on PyPI, create a **project-scoped token** for `slsm` and
  use that for future manual uploads.
- TestPyPI is a separate service: it needs its own account and token.
- Trusted Publishing avoids both tokens entirely.

Never commit a token. Prefer the `pypi` environment with Trusted Publishing.

## Scope

Publishing to PyPI distributes the Python package and the `slsm-server`
command. It does **not** publish the add-on to the Stremio catalog or GitHub
Pages; those are separate artifacts (`manifest.json`, `pages/`, `configure/`).
