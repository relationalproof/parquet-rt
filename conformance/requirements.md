# Maintaining the Parquet requirement inventory

[Ledger](requirements.toml) · [Generated report](../reports/requirements.md) · [Source pins](pins.sh)

Use the stable IDs to scope work and link issues. For example, `LOG-110` tracks
last-value-wins behavior for repeated MAP keys. A physical round trip alone
cannot show what an application sees after map reconstruction.

## What is counted

The audit reads the pinned Apache parquet-format checkout. It scans every
top-level Markdown chapter except CHANGES and CONTRIBUTING, plus
`src/main/thrift/parquet.thrift`. Proposals are outside this baseline.
Each case-insensitive whole-word MUST, SHALL or SHOULD has one row. This includes
examples, headings, repeated text and embedded code. Direct NOT modifiers can
cross a line break or Markdown emphasis. A negation elsewhere in the sentence
(such as “no statistics should ...”) is reflected in the rule description.

One source occurrence can introduce several constraints. Review its surrounding
paragraph, tables and examples. Selected additional constraints without these words
have level `OTHER`, including the five legacy LIST inference cases. There is no
automatic completeness check for implicit rules. Expand these manually. The
[Thrift member inventory](../reports/coverage.md) separately covers schema fields,
including those declared required. The [behavior examples](../reports/behavior.md)
track broader scenarios.

## Reviewing one rule

1. Look up the ID in the report. Follow the line link to the pinned source.
   Check conditions, legacy behavior and which side owns each obligation.
2. Add a targeted test in `conformance/test_*.py`. For reads, use independent
   inputs and expected values. For writes, inspect independently parsed bytes
   or use another engine. For rejection rules, assert the specific error and
   cover a valid neighboring input. Include malformed cases where relevant.
3. Edit the matching TOML entry. Keep its ID stable. Use `at` for the source
   line and `nth` for a second or later modal on that line (one-based).
   Use `read`, `write` and `negative` arrays of unique unittest method names
   including the `test_` prefix. A method may support more than one direction
   if its assertions cover both. Review the assertions manually. CI checks
   execution and links, and cannot determine semantic adequacy.
4. Run the checks below, review the report diff and commit it with the evidence.
   Keep the test and its scope visible in the issue handoff.

| Status | Required evidence |
|---|---|
| open | No linked test yet. Implementation may already exist. |
| partial | At least one test and a note explaining the gap or scope. |
| tested | Passing targeted evidence for each applicable direction. A rejection test alone is insufficient. |
| context | A reason for excluding a non-library obligation or observation. Use the context role only here. |

Use `role = "read"`, `"write"` or `"both"` for library behavior. Use
`"context"` for external responsibilities or non-behavioral text. Keep applicable
recommendations open or partial when untested. Document intentional deviations
in `note`. Passing examples give no guarantee for untested inputs.

## Checks

From the repository root, follow the [native setup](../README.md) first.
The inventory tests use Python 3.11+ and the pinned source checkout.

```sh
./conformance/fetch.sh
python3 -m unittest conformance.test_requirements
./check.sh --update
git diff -- conformance/requirements.toml reports/requirements.md
./check.sh
```

Both the native runner and portable CI check the generated report after the
complete test suite passes without skips. Only the native runner can update it.
A changed Apache revision requires a fresh review. Run `./conformance/fetch.sh`,
diff the old and new Apache texts, move anchors for retained rules, allocate
fresh IDs for new rules and update the ledger revision. Review deleted rules
in the commit message. Never renumber unrelated entries to restore ordering.
