# Publishing

Releases go to PyPI from GitHub Actions (`.github/workflows/publish.yml`) with trusted
publishing: no token is stored anywhere.

## One-time setup

1. Create the public repo `OddsLinkAPI/oddslink-python` and push `main`.
   Description: "Official Python client for the OddsLink sports odds API".
   Homepage: https://oddslink.app.
   Topics: sports-betting, odds-api, sportsbook, sports-odds, betting-odds, pinnacle,
   draftkings, fanduel, python.
2. Create a PyPI account at https://pypi.org (turn on 2FA).
3. Re-check the name is still free: https://pypi.org/pypi/oddslink/json should be 404.
   If it is taken, rename `name` in `pyproject.toml` (fallbacks: `oddslink-api`,
   `oddslink-client`); the import name stays `oddslink`.
4. Add a pending publisher at https://pypi.org/manage/account/publishing/:
   - PyPI project name: `oddslink`
   - Owner: `OddsLinkAPI`
   - Repository: `oddslink-python`
   - Workflow: `publish.yml`
   - Environment: `pypi`
5. In the GitHub repo settings, create the environment `pypi` (optionally with required
   reviewers).

## Each release

1. Run the examples against the live API once with a real key in your shell
   (`export ODDSLINK_API_KEY=...`; never commit it):
   `python examples/best_price.py`, `examples/scores.py`, `examples/props.py`,
   `examples/line_movement.py`.
2. Set the version in `src/oddslink/_version.py` and add a `CHANGELOG.md` entry.
3. Commit, then tag and push:

   ```bash
   git tag v0.1.0
   git push origin main v0.1.0
   ```

4. The publish workflow re-runs the tests, checks the tag matches the package version,
   builds, and uploads to PyPI.
5. Check https://pypi.org/project/oddslink/ and `pip install oddslink` in a clean
   environment.
