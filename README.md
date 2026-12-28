# ElevenLabs pronunciation dictionary checker

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

An independent offline preflight tool for maintainers of XML pronunciation lexicons (PLS) used with ElevenLabs speech workflows. Find likely first-match collisions, missing rules, empty replacements, format surprises and model-compatibility questions **before** uploading. No API key, account, SDK, internet connection, or audio generation is involved.

## Quick start

Requires Python 3.10 or newer. Clone this repository, enter its directory, and run:

```sh
python check_pls.py examples/valid.pls --strict --model eleven_v4
```

Expected output:

```text
Pronunciation dictionary check
Lexemes: 3 | Graphemes: 3 | Aliases: 1 | Phonemes: 2
Errors: 0 | Warnings: 0
```

Try reviewing a dictionary containing a repeated acronym and a questionable CMU token:

```sh
python check_pls.py examples/review.pls --strict
```

Expected output (exit 1):

```text
Pronunciation dictionary check
WARNING DUPLICATE_GRAPHEME [lexeme 2, grapheme 1]: Exact grapheme already occurs at lexeme 1, grapheme 1; review first-match behavior.
WARNING CMU_TOKEN_SHAPE [lexeme 3, replacement 1]: Expected uppercase letter tokens with optional stress digits 0, 1 or 2 (heuristic).
Lexemes: 3 | Graphemes: 3 | Aliases: 2 | Phonemes: 1
Errors: 0 | Warnings: 2
```

Use your own dictionary and produce a machine-readable report:

```sh
python check_pls.py path/to/dictionary.pls --strict --json > report.json
```

The checker does not modify the dictionary. Reporting identifies a lexeme and field by ordinal, never the actual pronunciation or grapheme string. Add `--source-lines` to include the one-based line where each finding's XML opening tag begins:

```sh
python check_pls.py examples/review.pls --strict --source-lines --json
```

Text reports append the line to the location, and JSON findings gain an integer `line` field. The existing ordinal and diagnostic messages remain unchanged. Root-level findings identify the lexicon opening tag (or the unexpected child element for `OTHER_LEXICON_ELEMENT`); rule and field findings identify the relevant opening tag, including multiline tags. These positions also work for UTF-16 input. Input errors before successful XML parsing have no source line. The default output is unchanged, and no rule text is exposed.

## What it checks

- PLS XML safety: refuses DTDs and custom entity declarations; bounds file size, element count and nesting.
- Expected PLS root namespace and version, nonempty rule text, grapheme/replacement presence, language and alphabet metadata.
- Exact repeated graphemes: case variants are intentionally distinct; no lowercasing or Unicode normalization is applied.
- Multiple graphemes or replacements receive an advisory to review interpretation. The ElevenLabs guide describes first-match dictionary behavior.
- IPA and CMU Arpabet declarations; CMU token shape is an intentionally conservative heuristic, not a phonetic dictionary.
- Optional `--model` compares a supplied ID with a documented list of models allowing dictionary phonemes. It merely warns if an ID is absent from this snapshot. Alias-only dictionaries do not trigger this warning.
- Text and JSON outputs support sharing findings or running in CI.

Exit codes: **0** no structural errors (warnings allowed unless `--strict`); **1** rule errors or strict warnings; **2** invalid command usage, unreadable/oversized file, malformed XML or unsafe XML. Review warnings before upload.

## More details and limitations

This is **not an official ElevenLabs utility**, not an XSD validator, and not a pronunciation evaluator. It does not guarantee provider acceptance or correct pronunciation, verify every IPA/CMU symbol, evaluate matching inside actual scripts, test voices, upload a file or call the API. It inspects a deliberately limited alias/phoneme-oriented subset of PLS. Other valid PLS features may receive warnings rather than full validation. It has not been tested against a live ElevenLabs account. For any important or unfamiliar pronunciation, consult the current official docs and test using your authorized chosen voice/model.

The optional model list reflects the published ElevenLabs pronunciation-dictionary guide consulted on December 28, 2026. Provider support may change. No claims are made about language-specific model support. The CMU check only verifies token shape, not word pronunciation.

Official references:

- [Using pronunciation dictionaries (ElevenLabs)](https://elevenlabs.io/docs/eleven-api/guides/how-to/text-to-speech/pronunciation-dictionaries)
- [Text-to-speech best practices (ElevenLabs)](https://elevenlabs.io/docs/overview/capabilities/text-to-speech/best-practices)
- [Pronunciation Lexicon Specification (W3C)](https://www.w3.org/TR/pronunciation-lexicon/)

## Run tests

```sh
python -m unittest discover -s tests -v
```

Tests include valid and invalid dictionaries, cases, duplicates, XML safety, bounded parsing, model advisory, CLI exit codes and redaction. No network or third-party package required.

## Contribute

Community feedback, bug fixes and focused new features are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and [ROADMAP.md](ROADMAP.md). Please use synthetic test cases only; never post a private dictionary, access token or customer script. See [SECURITY.md](SECURITY.md).

Licensed under [MIT](LICENSE). ElevenLabs is a third-party product name used descriptively; this project is unaffiliated and does not represent its provider.
