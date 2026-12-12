# check-ui-kit.mjs fixtures

Test data for `node scripts/check-ui-kit.mjs --self-test` (also `yarn check:selftest`). Never imported by the app,
never built, outside `src/` so no other check or test reads it.

- `pass/`: a tiny frontend that follows every rule; the script must exit 0 with 0 problems.
- `fail/`: the same frontend with one or more breaks of every rule; the script must exit 1 and report exactly the
  counts in `fail/expected.json`.
