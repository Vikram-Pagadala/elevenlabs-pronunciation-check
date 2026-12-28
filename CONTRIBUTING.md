# Contributing

1. Open or discuss a focused issue describing the reproducible behavior, not private customer data.
2. Fork, then create a branch with a descriptive name.
3. Add a synthetic fixture or test showing the problem first. Maintain Python 3.10+ standard-library compatibility.
4. Implement the change and run:
   `python -m unittest discover -s tests -v`
   `python check_pls.py examples/valid.pls --strict --json`
5. Open a pull request with the problem, actual command output, and tradeoffs. Cite official documentation for any provider-specific behavior.
6. Keep changes local/offline by default. Never execute pronunciation text, fetch XML schemas, upload files, or require keys in tests.

Keep reports redacted and handle data limits conservatively. A passing local check must not promise real account acceptance, accurate audio or model compatibility. Be kind, respect reviewers, and ask if scope is unclear.
