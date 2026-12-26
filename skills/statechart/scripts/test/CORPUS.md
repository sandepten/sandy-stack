# Statechart corpus artifact policy

The directories under `corpus/` are test cases. Do not place this manifest in
that directory: the corpus tests enumerate its children as case names.

## Artifact classes

### Source fixtures

- `*.tla` is a TLA+ specification or an imported helper module.
- `*.cfg` is the TLC configuration for the case.
- `view.mjs` is an optional view fixture used by the command and chart tests.

These are the inputs and supporting source for a case.

### Committed golden outputs

- `chart.mmd`, `report.md`: command output compared by `corpus.test.ts`,
  `cli.test.ts`, and rendering tests.
- `graph.dot`: the recorded state graph replayed by chart tests.
- `sany.out`: the recorded SANY/TLC front-end messages used by chart tests.
- `ChartRun.out`, `verdict-*.out`: recorded TLC runs used to validate chart
  marks, counterexample paths, and plain TLC output.
- `ChartRun.exit`, `verdict-*.exit`: recorded exit-status markers. Their
  presence and values affect whether a chart is expected and what command
  status the tests expect.

The `.out` and `.exit` suffixes do not make these disposable logs. They are
committed golden fixtures. Keep them with their case and update them only as a
deliberate corpus refresh.

## Disposable output

No disposable run output is committed in the corpus today. Local runs may
create `ChartRun.tla`, `meta-*`, `tmp-*`, and `*.log` files under test working
directories; the repository `.gitignore` excludes those narrow patterns. The
test suites normally write run output to temporary directories outside the
checkout.

Do not delete a corpus artifact merely because it is not read by
`corpus.test.ts`: the chart, CLI, replay, and TLC-output tests have different
consumers. Before removing anything, search all files under
`skills/statechart/scripts/test/` and run the focused tests.
