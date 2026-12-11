# check-design.mjs fixtures

Test data for `node scripts/check-design.mjs --self-test` (also `yarn check:selftest`). Never imported by the app,
never built, outside `src/` so no other check or test reads it.

- `pass/`: token-only sources (literals only in `src/design/tokens.css`, in comments and in a test file) and a clean
  `built/` folder; the script must exit 0 with 0 problems.
- `fail/`: one or more breaks of every rule; the script must exit 1 and report exactly the counts in
  `fail/expected.json`.
