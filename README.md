# Settings Doc Check

Check whether a Pydantic settings class, a sample dotenv file and a README
configuration table agree on variable names. Run it in CI when settings change:

```sh
python settings_doc_check.py src/myapp/config.py .env.example README.md
```

Python 3.10+, no dependencies. The check parses source without importing it,
reads only the three named files and reports only names, not dotenv values.
Exit 0 means match, 1 means drift, and 2 means the inputs cannot be checked.

Designed for an ordinary, directly declared `Settings(BaseSettings)` class
with annotated fields and an optional literal `SettingsConfigDict` prefix.
The first column of the Markdown table under `Configuration` holds environment
variable names. Use `--class-name` or `--heading` to choose a different name.
Variables outside the app prefix are out of scope. Do not point it at a
production dotenv file; use the checked-in example.

This checks name coverage only, not defaults, variable order or runtime
behavior. Aliases, inherited fields, and custom settings sources are outside
the supported contract.

## Verified example

At CodeMind revision `ad8b7bb`, the sample omits nine application names and
the README table omits one. An in-memory control that adds those names passes
against the same settings source. See [CodeMind #15](https://github.com/Tuhin-SnapD/codemind/issues/15).

Run `python -m unittest -v` for the regression tests.
