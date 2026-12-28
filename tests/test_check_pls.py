import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_pls import check, InputError, MAX_BYTES, MAX_DEPTH, MAX_ELEMENTS, NS

ROOT = Path(__file__).resolve().parents[1]


def pls(body, attrs='version="1.0" alphabet="ipa" xml:lang="en-US"'):
    return f'<lexicon xmlns="{NS}" {attrs}>{body}</lexicon>'.encode("utf-8")


ALIAS = "<lexeme><grapheme>X</grapheme><alias>example</alias></lexeme>"
PHONEME = "<lexeme><grapheme>X</grapheme><phoneme>ɛks</phoneme></lexeme>"


class ValidatorTests(unittest.TestCase):
    def codes(self, report):
        return {finding.code for finding in report.findings}

    def test_valid_fixture_and_case_variants(self):
        report = check((ROOT / "examples/valid.pls").read_bytes(), "eleven_v4")
        self.assertEqual((report.lexemes, report.graphemes, report.aliases, report.phonemes), (3,3,1,2))
        self.assertEqual((report.errors, report.warnings), (0,0))

    def test_duplicate_and_cmu(self):
        report = check((ROOT / "examples/review.pls").read_bytes())
        self.assertEqual(self.codes(report), {"DUPLICATE_GRAPHEME", "CMU_TOKEN_SHAPE"})

    def test_duplicate_across_rule_kind(self):
        report = check(pls(ALIAS + PHONEME))
        self.assertIn("DUPLICATE_GRAPHEME", self.codes(report))
        self.assertNotIn("X;", report.to_text())

    def test_missing_grapheme_and_replacement(self):
        report = check(pls("<lexeme/><lexeme><grapheme>   </grapheme><alias/></lexeme>"))
        self.assertEqual(self.codes(report), {"NO_GRAPHEME", "NO_REPLACEMENT", "EMPTY_RULE_TEXT"})
        self.assertEqual(report.errors, 4)

    def test_wrong_namespace_and_root(self):
        self.assertIn("ROOT", self.codes(check(b"<lexicon/>")))
        self.assertIn("ROOT", self.codes(check(f'<bad xmlns="{NS}"/>'.encode())))

    def test_wrong_version_language_alphabet(self):
        report = check(pls(ALIAS, 'version="2" alphabet="other"'))
        self.assertEqual(self.codes(report), {"VERSION", "MISSING_LANGUAGE", "ALPHABET"})

    def test_missing_alphabet_with_phoneme(self):
        report = check(pls(PHONEME, 'version="1.0" xml:lang="en-US"'))
        self.assertIn("MISSING_ALPHABET", self.codes(report))
        self.assertIn("PHONEME_ALPHABET", self.codes(report))

    def test_cmu_valid_token_shape_stress_optional(self):
        report = check(pls(PHONEME.replace("ɛks","K AE1 SH AH"), 'version="1.0" alphabet="cmu-arpabet" xml:lang="en-US"'))
        self.assertEqual(report.warnings, 0)

    def test_per_phoneme_alphabet_override(self):
        report = check(pls(PHONEME.replace("<phoneme>ɛks", '<phoneme alphabet="cmu-arpabet">K AE3 SH')))
        self.assertIn("CMU_TOKEN_SHAPE", self.codes(report))

    def test_model_warning_only_if_phonemes(self):
        self.assertNotIn("MODEL_SUPPORT", self.codes(check(pls(ALIAS), "unknown")))
        self.assertIn("MODEL_SUPPORT", self.codes(check(pls(PHONEME), "unknown")))
        self.assertNotIn("MODEL_SUPPORT", self.codes(check(pls(PHONEME), "eleven_v3")))

    def test_nested_and_whitespace(self):
        report = check(pls("<lexeme><grapheme><bad/></grapheme><alias> hello </alias></lexeme>"))
        self.assertEqual(self.codes(report), {"NESTED_RULE_TEXT", "EDGE_WHITESPACE"})
        self.assertEqual(report.errors, 1)

    def test_explicit_multiple_variants(self):
        report = check(pls("<lexeme><grapheme>a</grapheme><grapheme>A</grapheme><alias>one</alias><alias>two</alias></lexeme>"))
        self.assertEqual(self.codes(report), {"MULTIPLE_GRAPHEMES", "MULTIPLE_REPLACEMENTS"})

    def test_unknown_elements_reported_not_executed(self):
        report = check(pls("<meta/>" + ALIAS.replace("</lexeme>", "<other/></lexeme>")))
        self.assertEqual(self.codes(report), {"OTHER_LEXICON_ELEMENT", "OTHER_LEXEME_ELEMENT"})

    def test_no_lexemes(self):
        self.assertIn("NO_LEXEMES", self.codes(check(pls(""))))

    def test_escaped_entities_and_doctype_comment_are_safe(self):
        report = check(pls("<!-- <!DOCTYPE ignored> -->" + ALIAS.replace("X", "A&amp;B")))
        self.assertEqual(report.errors, 0)

    def test_dtd_internal_and_external_rejected(self):
        for raw in (
            b'<!DOCTYPE lexicon [<!ENTITY x "SECRET">]><lexicon>&x;</lexicon>',
            b'<!DOCTYPE lexicon SYSTEM "file:///secret"><lexicon/>',
        ):
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(InputError, "DTD"):
                    check(raw)

    def test_utf16_dtd_rejected(self):
        raw = '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE lexicon [<!ENTITY x "no">]><lexicon/>'.encode("utf-16")
        with self.assertRaisesRegex(InputError, "DTD"):
            check(raw)

    def test_valid_utf16_accepted(self):
        raw = ('<?xml version="1.0" encoding="UTF-16"?>' + pls(ALIAS).decode("utf-8")).encode("utf-16")
        self.assertEqual(check(raw).errors, 0)

    def test_bad_xml_and_size(self):
        with self.assertRaisesRegex(InputError, "Malformed"):
            check(b"<lexicon>")
        with self.assertRaisesRegex(InputError, "exceeds"):
            check(b" " * (MAX_BYTES + 1))

    def test_depth_limit(self):
        with self.assertRaisesRegex(InputError, "depth"):
            check(b"<r>" * (MAX_DEPTH + 1) + b"</r>" * (MAX_DEPTH + 1))

    def test_element_count_limit(self):
        with self.assertRaisesRegex(InputError, "element-count"):
            check(b"<r>" + b"<x/>" * MAX_ELEMENTS + b"</r>")

    def test_report_redacts_rule_text(self):
        secret = "private-vocabulary"
        report = check(pls(ALIAS.replace("X",secret) * 2), "unknown")
        self.assertNotIn(secret, report.to_json())
        self.assertNotIn(secret, report.to_text())

    def test_optional_source_lines_follow_elements(self):
        raw = f"""<?xml version="1.0"?>
<!-- synthetic comment -->
<lexicon xmlns="{NS}" version="2" alphabet="cmu-arpabet" xml:lang="en">
  <meta>
    <nested/>
  </meta>
  <lexeme>
    <grapheme>synthetic-private-term</grapheme>
    <alias>synthetic-private-rule</alias>
  </lexeme>
  <?sample ignored?>
  <lexeme>
    <grapheme
      >synthetic-private-term</grapheme>
    <phoneme>secret-phoneme</phoneme>
    <other/>
  </lexeme>
  <lexeme/>
</lexicon>""".encode()
        plain = check(raw)
        report = check(raw, source_lines=True)
        expected = {
            "VERSION": 3, "OTHER_LEXICON_ELEMENT": 4, "OTHER_LEXEME_ELEMENT": 16,
            "DUPLICATE_GRAPHEME": 13, "CMU_TOKEN_SHAPE": 15,
            "NO_GRAPHEME": 18, "NO_REPLACEMENT": 18,
        }
        findings = json.loads(report.to_json())["findings"]
        self.assertEqual({item["code"]: item["line"] for item in findings}, expected)
        self.assertIn("[lexeme 2, grapheme 1, line 13]", report.to_text())
        for item in findings:
            item.pop("line")
        self.assertEqual(findings, json.loads(plain.to_json())["findings"])
        self.assertNotIn("line", json.loads(plain.to_json())["findings"][0])
        self.assertNotIn(", line ", plain.to_text())
        for secret in ("synthetic-private-term", "synthetic-private-rule", "secret-phoneme"):
            self.assertNotIn(secret, report.to_text())
            self.assertNotIn(secret, report.to_json())

    def test_source_lines_utf16_crlf(self):
        xml = '<?xml version="1.0" encoding="UTF-16"?>\r\n' + f'<lexicon xmlns="{NS}" version="1.0" alphabet="ipa" xml:lang="en">\r\n' + (
            '<lexeme>\r\n<grapheme>hidden-example</grapheme>\r\n<alias/>\r\n'
            '</lexeme>\r\n</lexicon>')
        report = check(xml.encode("utf-16"), source_lines=True)
        finding = json.loads(report.to_json())["findings"][0]
        self.assertEqual((finding["code"], finding["line"]), ("EMPTY_RULE_TEXT", 5))
        self.assertNotIn("hidden-example", report.to_json())

    def test_source_lines_do_not_weaken_xml_safety(self):
        raw = '<!DOCTYPE lexicon [<!ENTITY x "private">]><lexicon>&x;</lexicon>'
        with self.assertRaisesRegex(InputError, "DTD"):
            check(raw.encode("utf-16"), source_lines=True)


class CLITests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "check_pls.py"), *map(str,args)],
                              capture_output=True, text=True)

    def test_valid_json(self):
        p = self.run_cli(ROOT/"examples/valid.pls", "--strict", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["warnings"], 0)

    def test_strict_warning_nonzero(self):
        p = self.run_cli(ROOT/"examples/review.pls", "--strict")
        self.assertEqual(p.returncode, 1)
        self.assertIn("Errors: 0 | Warnings: 2", p.stdout)
        self.assertEqual(self.run_cli(ROOT/"examples/review.pls").returncode, 0)

    def test_optional_source_lines_cli(self):
        path = ROOT / "examples/review.pls"
        p = self.run_cli(path, "--strict", "--json", "--source-lines")
        self.assertEqual(p.returncode, 1, p.stderr)
        findings = json.loads(p.stdout)["findings"]
        self.assertEqual([f["line"] for f in findings], [4, 5])
        text = self.run_cli(path, "--source-lines")
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn(", line 4]", text.stdout)

    def test_missing_file_structured_error(self):
        p = self.run_cli(ROOT/"examples/absent.pls", "--json")
        self.assertEqual(p.returncode, 2)
        self.assertEqual(json.loads(p.stdout)["findings"][0]["code"], "INPUT")
        self.assertNotIn(str(ROOT), p.stdout)

    def test_structure_error_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "missing-replacement.pls"
            path.write_bytes(pls("<lexeme><grapheme>a</grapheme></lexeme>"))
            p = self.run_cli(path)
            self.assertEqual(p.returncode, 1)
            self.assertIn("NO_REPLACEMENT", p.stdout)

    def test_parse_failure_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.pls"
            path.write_text("<oops")
            for options in ((), ("--source-lines",)):
                with self.subTest(options=options):
                    p = self.run_cli(path, "--json", *options)
                    self.assertEqual(p.returncode, 2)
                    report = json.loads(p.stdout)
                    self.assertEqual(report["errors"], 1)
                    self.assertNotIn("line", report["findings"][0])


if __name__ == "__main__":
    unittest.main()
