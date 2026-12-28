# Security and privacy

The CLI reads one explicitly selected local input file. It performs no network calls and only writes a report to stdout. Parsing refuses DTDs and custom entity declarations; maximum input length is 2 MiB, XML depth 32 and element count 50,000. Inputs remain untrusted despite these limits.

Do not submit actual private brand pronunciation data, transcripts, model credentials or customer names in public issues or fixtures. Use minimal synthetic reproductions. A report contains positions and diagnostic codes, not the grapheme or pronunciation values.

Report suspected security defects privately through the repository's private vulnerability reporting feature if enabled; otherwise ask maintainers for a private channel in a public issue without payloads or sensitive data. Include affected version and a safe reproduction privately. This project doesn't claim complete protection, XML schema validity or ElevenLabs acceptance.
