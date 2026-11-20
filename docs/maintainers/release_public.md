# Releasing

During review the repository is served through a mirror that shows files, offers a ZIP download, and rewrites the owner, organisation and repository names wherever they appear. The repository is laid out for that:
- the package name (`ale_amend`) is independent of the repository name;
- every tracked file is text and under 1 MB (`tools/release_check.py`, run by `tests/test_release_files.py`);
- the build order is kept as a file (`docs/development_history.md`, from `tools/history_digest.py`).

## Before each push to the mirror

```bash
uv run pytest
```

```bash
python tools/release_check.py --history
```

```bash
python tools/history_digest.py && python tools/gen_patch_docs.py
```

Then refresh the mirror from the source repository.

## After acceptance

1. Fill in the author placeholders: `LICENSE` and `NOTICE` (copyright line), `CITATION.cff` (authors, plus the paper's title and DOI) and `pyproject.toml` (`authors`); add an authors section to the README.
2. Add a `.mailmap` that maps the commit identity to the real authors. It changes how `git log` shows authors and keeps every commit hash.
3. Add the paper citation and the public repository URL to the README.
4. Make the repository public and tag `v1.0.0`.
