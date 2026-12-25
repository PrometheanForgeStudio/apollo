# Apollo asset pipeline

The part of Apollo that does the work: providers, pipelines, the asset library, validation,
licence records and engine checks. Standard library only (Python 3.11+), so it runs from a
terminal with no setup, and Apollo's server runs it as a separate process.

```bash
cd packages/pipeline
STUDIO_REPO_ROOT=/path/to/game python3 -m tools --help
python3 -m unittest discover -s tools/tests -t .
```

On Windows, set the variable with `$env:STUDIO_REPO_ROOT="C:\path\to\game"` and use `py -3`.

The web app draws its command forms from `python -m tools.lib.schema`, so a new command or
option appears there with no web change.
