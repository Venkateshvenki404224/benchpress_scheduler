# check-bundle.mjs fixtures

Test data for `node scripts/check-bundle.mjs --self-test` (also `yarn check:selftest`).

- `pass.json`: a report shaped like `.reports/bundle.json` with every closure within budget; the check must exit 0.
- `fail.json`: guest booking JS and CSS and host dashboard JS each just over budget, one chunk with vue-sonner and one
  root the build did not have; the check must exit 1 with exactly the problems in `fail.expected.json`.
- The self-test also runs the Vite plugin on a small fake Rollup bundle and checks the closures, CSS and gzip sizes.
