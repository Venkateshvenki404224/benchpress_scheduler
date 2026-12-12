"""Scale and load harness (docs/qa/scale-test-plan.md). Not part of the test suite: no module here starts with
`test_`, so `run-tests` never collects them.

Every entry point refuses to run unless the site config has `scheduler_load_site: 1` (set only on the dedicated
load site, schedload.localhost). Nothing here may ever run on a site with real or demo data.

    gen.run(size="small" | "mid" | "full", seed=42, ...)     data generator, resumable, deterministic
    bench.run(label="small", ...)                             benchmarks, writes JSON under sites/<site>/loadtest/
"""
