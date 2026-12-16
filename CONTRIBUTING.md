# Contributing to Recall

Start with the [setup guide](docs/SETUP.md) and [architecture](docs/ARCHITECTURE.md). Reproduce the behavior in a fresh fictional workspace. Include the question, effective date, knowledge cutoff and workflow in a regression case. Avoid real company data, private logs and keys.

1. Make one focused change and add a test for the behavior it protects.
2. Use `make lint` and `make verify` after `make install`. Run `make audit` for browser or benchmark changes. Follow [deployment](docs/deploy.md) for container checks.
3. For a visible UI change, include before and after screenshots of fictional data at desktop and phone widths. Check keyboard navigation, empty results, error handling and narrow screens.
4. Keep model and corpus changes versioned. Retain earlier published results and explain any change to denominators. The [architecture](docs/ARCHITECTURE.md) describes system boundaries.
5. In the review description, state what changed, how to reproduce it, the exact checks performed, any skipped checks and whether a migration or rollback is required.

The initial benchmark is deterministic. A failing baseline can be useful experimental evidence. Never suppress failed trials to improve the score.
