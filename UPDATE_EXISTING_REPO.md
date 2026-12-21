# Updating your existing GitHub repository

This archive is a self-contained upgrade. It has no Git history, credentials, or remote configuration.

1. Download the ZIP and double-click it in Finder. The extracted folder is named `pead-backtester-v2`.
2. Open your **existing** local repository in VS Code. In its terminal, run `git status` and `git remote -v` to verify you're in the right folder and the remote is `https://github.com/flaviamb11/pead-backtester.git`. Commit or otherwise back up unrelated work before copying over existing project files.
3. Copy the new files into the existing repository, preserving its Git metadata. On macOS, assuming the extracted folder is in Downloads:

```bash
ditto "$HOME/Downloads/pead-backtester-v2" .
```

If Finder added a suffix to the extracted directory, adjust the path. Do not delete your `.git` directory or force push. Earlier prototype outputs named `equity.csv`, `metrics.csv`, or `performance.png` in the repository root are stale; review them and remove or archive them before committing if they only contain the old demo results. The new outputs are under `results/demo` and `results/latest`.

4. Set up and test Python:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python backtest.py --demo
python -m streamlit run dashboard.py
```

5. Stop Streamlit with Ctrl+C. Review your changes and push when ready.

```bash
git status --short
git add README.md UPDATE_EXISTING_REPO.md TESTING.md backtest.py dashboard.py requirements.txt pyproject.toml .gitignore .github .streamlit pead tests data results/demo
git diff --cached --stat
git commit -m "Upgrade PEAD backtester with risk controls, research validation and dashboard"
git push
```

This staging command excludes `.venv`, the latest generated output, and `data/private/` via the supplied ignore rules. Check the staged list for other files before pushing. The repository owner controls whether the project and the Streamlit deployment are public.

The GitHub repository should then reflect your new Python project. Follow the deployment section of the README for a live recruiter-facing demo.
