# Contributing

Thanks for your interest in improving this project.

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate  # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
```

## Guidelines

- Keep modules dependency-light and independently testable -- each module
  under `src/governance/` should be usable on its own, not only as part of
  the full pipeline.
- Add or update tests under `tests/` for any behavioral change. `pytest`
  must pass with zero failures before opening a pull request.
- Prefer clear, explicit code over cleverness. This is a reference
  implementation that people will read to learn the pattern, not just run.
- Update `docs/architecture.md` and the README if you change the shape of
  the pipeline (new stages, new modules, changed data flow).
- Run `python scripts/generate_charts.py` and commit the regenerated PNGs
  under `docs/images/` if you change chart-producing code or the sample
  data it renders from.

## Reporting issues

Please open an issue describing the problem, the expected behavior, and
steps to reproduce if applicable.
