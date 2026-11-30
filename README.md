# frontera-runner

One subject in. One sealed receipt out. Four instruments that live in four other repositories,
called as subprocesses, never imported.

The point is not to run four linters. The point is to publish **one** verdict a pull request can
read, in which an instrument that had nothing to measure says so by name instead of returning a
green zero.

```
frontera-runner <sujeto>                                 # Markdown for a PR check
frontera-runner <sujeto> --json                          # the canonical receipt
frontera-runner diff --base b.json --head h.json         # the gate: what the PR changed
ceros-implicitos <árbol>                                 # where a tree writes a zero it did not measure
ceros-implicitos --base <base> <head>                    # the gate for that census: what the change added
```

## Why this exists

Three of the four instruments return `2` when they find no universe: `fiber-ast-lint` with no
Python analysed, `test-ordinal-ratchet` with no test file parsed, `ts-py-anchor-guard` with
nothing evaluable. A composite runner that folds `2` into "0 findings" turns *we did not look* into
*we looked and it is clean* — the exact defect the four instruments were built to refuse, reintroduced
at the layer that aggregates them.

So the runner maps every exit code each instrument can emit, and the two states that mean "no
measurement" carry a machine-readable reason:

| state | meaning | carries `hallazgos`? |
|---|---|---|
| `APLICABLE` | the instrument ran over a universe it saw | yes, an integer |
| `NO_APLICABLE` | there was nothing to measure, and the reason is on the row | no, `null` |
| `NO_MEDIDO` | there was something to measure and it was not measured | no, `null` |
| `NO_EJECUTADO` | the instrument's repository is not where `--raiz` says | no, `null` |

## The four instruments

Called as `python -m <module> <args>` with the subject as the working directory, and with
`PYTHONPATH` pointing at the instrument's own repository — a `src/` layout is not optional.

| instrument | invocation | exit codes |
|---|---|---|
| `git-complement-audit` | `-m git_complement_audit . --json` | `0` nothing outside `HEAD` · `1` orphan code or secret risk · `2` invalid repository |
| `fiber-ast-lint` | `-m fiber_ast_lint.cli . --json` | `0` no candidates · `1` candidates · `2` empty universe · `4` does not reconcile |
| `test-ordinal-ratchet` | `-m ordinal_ratchet.cli . --json` | `0` nothing grew · `1` new collision or counter · `2` no universe / not comparable |
| `ts-py-anchor-guard` | `-m ts_py_anchor_guard.anchor_oracle --manifest <m> --json` | `0` conforming · `1` diverging · `2` not measured · `20` bad invocation |

`2` is mapped per instrument, not by convention: for `fiber-ast-lint` and `test-ordinal-ratchet`
it means *no subject* and becomes `NO_APLICABLE`; for the audit and the guard it means *could not
measure* and becomes `NO_MEDIDO`. An exit code no contract declares is `RC_NO_DECLARADO`, never a
guess.

A run whose instrument exits on a "measured" code without publishing its counters is
`SALIDA_SIN_HALLAZGOS_DECLARADOS` — not a zero. The reader that turned a missing list into an
empty one was the first bug this repository found in itself, and the `medido_es_numero` law below
is what caught it.

## Findings are counted from their names, not from a counter

Every accepted payload is read twice: once for the number the instrument declares, and once for a
census of the findings themselves. The census is built from the payload's own detail lists and each
row that cannot be named is `SALIDA_SIN_IDENTIDADES`; a census whose size disagrees with the
declared counter is `IDENTIDADES_NO_RECONCILIAN`. Both are `NO_MEDIDO` with a reason, never a
number somebody typed. `hallazgos` in the receipt is `len(census)` — the identity list is what the
`diff` subtracts, so it must be the thing that was counted.

| instrument | identity of one finding |
|---|---|
| `git-complement-audit` | `class｜path｜root` |
| `fiber-ast-lint` | `archivo｜qualname-o-<modulo>｜familia｜forma｜poblacion` |
| `test-ordinal-ratchet` | `kind｜path｜scope｜name` |
| `ts-py-anchor-guard` | `DIVERGE｜par｜ancla` (its unit is the **pair**, see below) |

Two deliberate omissions: the audit's identity carries no `oid`/`size` (a finding that moved
object is the same finding at the same path) and the fibre's carries no line number (a finding that
shifted lines is not a new finding). Line numbers and object ids are precisely what a pull request
changes without changing the defect. The fibre's scope is read the way the instrument prints it:
a candidate at module level carries no `qualname` and is named `<modulo>`, because its own text
output says so (`fn=<modulo>`, `src/fiber_ast_lint/cli.py:34`) and treating that empty string as a
missing name threw away a nine-candidate census on `torproject/stem` before `0.2.4`.

The guard is the exception that shaped the design: it rolls `divergen` up **per pair**, not per
anchor, so a per-anchor census would fail to reconcile against a correct instrument. Its
reconciliation is therefore a partition — every pair is named exactly once, and a pair is in the
diverging set if and only if it is not clean. A pair that reports `rc: 0` while naming a broken
anchor is `IDENTIDADES_NO_RECONCILIAN`, which is how a self-contradictory payload is caught instead
of being read as a clean run.

## Where the instruments are found: two routes, and a promise

| route | when | `procedencia` | `commit` |
|---|---|---|---|
| `CLON` | `--raiz` names a directory of sibling checkouts, or they sit next to this repository | `CLON` | measured with `git rev-parse` |
| `PAQUETE` | no `--raiz`, no sibling, but the module is importable by this interpreter | `PAQUETE` | `null`: an installation has no history to read |

`--raiz` is a promise. Passing it means *measure exactly these checkouts*, so a missing sibling is
`INSTRUMENTO_AUSENTE` and an installed copy is never substituted for the tree that was asked about.
Omitting it means *find them*, which is the only route a consumer repository has: it has no four
sibling clones, and it installs the instruments into the environment instead.

When both routes come up empty the row is `INSTRUMENTO_AUSENTE`, and it now carries a `remedio`:
one copyable line that adds the release asset the instrument's contract was measured against. It
is not advice — it is the command the run was trying to be, with the missing bytes named, so a
reader is never left holding a name with no public artefact behind it. None of the four instruments
is on the index — `pypi.org/pypi/<instrumento>/json` answered `404` for all four on 2026-11-28.
This runner is, but only at the versions published there — `0.2.0` while the receipt was signed
by `0.2.5` — so the remedy fetches the runner as its own release asset, from the tag that carries
it. That is not a preference: the index form was run verbatim on 2026-11-28 and `uvx` answered `No
solution found`. A remedy nobody can paste is a citation.

A pin (`--pines archivo.json`, `{"instrumento": {"commit": …, "version": …}}`) is a **declaration**
and never a measurement. In `CLON` it is checked against the commit that was read (`VERIFICADO` /
`DIVERGE`); in `PAQUETE` it cannot be, and the row says `NO_VERIFICABLE` rather than claiming a
agreement it did not observe.

What makes the two routes comparable is the digest: `huella` is taken over the package's `.py`
files by **relative** path and content, so the same bytes installed under `site-packages/` and
checked out under `src/` seal identically. Measured on 2026-11-28 over the four instruments at
`git-complement-audit@1c73546`, `fiber-ast-lint@753a951`, `test-ordinal-ratchet@36e8b27`,
`ts-py-anchor-guard@02e8fe3`: **four of four huellas equal** between the installed and the checked
out copy, and the generator's huella equal too. Only `procedencia` and `commit` differ.

A tree somebody is writing has no digest. The walk lists `.py` files and then reads them, so a file
that a build removes in between used to raise `FileNotFoundError` out of the whole receipt — it did,
once in about 140 full suites, and read as flake. A directory that vanished was worse: `os.walk`
skips it silently and the digest that follows is a valid `sha256:` of a tree nobody has. The walk is
retried, and a tree that keeps moving answers `null` — `NO_MEDIDO`, never a number that reads as
one.

## The triage, and the reasons it publishes

Before any subprocess, the subject is read once — manifests, languages, test files, whether it is
a git tree — and each instrument is admitted or refused **by name**:

| reason | refused when |
|---|---|
| `SIN_ARBOL_GIT` | the subject is not a git work tree (`git-complement-audit`) |
| `SIN_SUPERFICIE_PYTHON` | no `.py` file, tests included (`fiber-ast-lint`) |
| `SIN_ARCHIVOS_DE_PRUEBA` | no test file matched (`test-ordinal-ratchet`) |
| `SIN_SUPERFICIE_TYPESCRIPT` | no `.ts`/`.tsx` (`ts-py-anchor-guard`) |
| `SIN_MANIFIESTO_DE_ANCLA` | TypeScript but no `ts-py-anchor.json` or equivalent |

`--forzar-todos` skips the gate and runs all four. It exists to measure what the gate saves; it is
not for publishing a check.

## The receipt

`--json` writes the canonical form: sorted keys, `ensure_ascii=False`, two-space indent, one
trailing newline, and `sello` = `sha256` over that form without the seal. Every executor carries
its own identity — `version`, `commit` of its repository (`null` when installed), `huella`, a
`sha256` over its package's `.py` files by relative path and content, and `procedencia`. A row that
could not find its instrument also carries `remedio`, the line that installs the missing bytes; an
`APLICABLE` row has no such field, because it has nothing to remedy. Five laws
are checked over the body (`schema: 2`):

| law | what it refuses |
|---|---|
| `particion` | applicable + not applicable + not measured + not executed must equal the instrument count |
| `identidad_de_ejecutores` | an `APLICABLE` row without version and digest, or without a commit unless it is `PAQUETE` |
| `medido_es_numero` | an `APLICABLE` row whose findings are `null` |
| `hallazgos_nombrados` | an `APLICABLE` row whose findings are not the size of its own identity list |
| `estado_sin_medicion_nombra_su_razon` | any state other than `APLICABLE` with an empty reason |

A receipt that fails its own seal or its laws exits `3`, and nothing below it is worth reading.

### Determinism

No timestamp anywhere; `PYTHONHASHSEED=0`; `PYTHONDONTWRITEBYTECODE=1` so the runner never leaves a
`__pycache__` inside an instrument's checkout; every environment variable not on the allowlist
dropped; every list sorted; no absolute path in the receipt (the subject's path and `--raiz` are
masked as `<sujeto>` and `<herramientas>`). Two runs over one tree must produce the same bytes:

```
frontera-runner /ruta/sujeto --json --recibo uno.json >/dev/null
frontera-runner /ruta/sujeto --json --recibo dos.json >/dev/null
cmp uno.json dos.json && echo "byte-identical"
```

Masking is what makes the seal portable, not just stable: the same tree copied to
`/tmp/clon-uno` and to `/tmp/clon-dos-con-nombre-mas-largo` (2 files, 1 test, no `.git`) produced
one seal, `sha256:d1c706c5e55b5…497`, from both paths.

Measured again on 2026-11-28 with the **real** instruments instead of fakes, and with live `.git`
history on both sides: one subject cloned to `/tmp/inv/a` and to
`/tmp/inv/una/ruta/bastante/mas/profunda/b`, run in `PAQUETE` mode, produced the byte-identical
receipt `8b009823e3654804…5e4b8` from both paths, and the same seal again on a second consecutive
run. Path invariance is a property of the digest, not of the length of the directory name.

### Exit codes of the runner

| code | meaning |
|---|---|
| `0` | at least one instrument measured, all measured clean |
| `1` | measured, with findings: actionable |
| `2` | nothing measurable (`SIN_SUPERFICIE`) or a hole in the measurement (`HUECO_DE_MEDICION`) |
| `3` | the receipt failed its own seal or laws: not a verdict about the subject |
| `20` | bad invocation |

`2` outranks `1` in the sense that an unmeasured row is never read as a clean one; a finding still
exits `1`.

## The differential gate: `diff`

A seal nobody reads is decoration. In a pull request the reader is the comparison between the
receipt of `base.sha` and the receipt of `head.sha`:

```
frontera-runner diff --base recibo-base.json --head recibo-head.json --md comentario.md
```

The order of the checks is the contract, because each one makes the next meaningless:

1. **Both seals are recomputed before a single executor is read.** A body that no longer matches
   its own digest is a document somebody edited; what it says about findings does not matter.
   `SELLO_NO_RECOMPONE`. Both receipts must also close their laws (`LEYES_NO_CIERRAN`) and carry
   the schema this reader knows: two different schemas are `ESQUEMAS_DISTINTOS`, and a pair that
   agrees on an older schema is `RECIBO_NO_COMPARABLE` — a v1 receipt has no census to subtract.
2. **A measurement that disappeared is a loss, and a loss is never a resolution.** If an instrument
   was `APLICABLE` in base and is not in head — the pull request deleted the anchor manifest, say —
   the row is `PERDIDA_DE_MEDICION` with the count of findings that went unmeasured, and the gate
   exits `2`. Reading that as "0 findings, all fixed" is the false green this repository exists to
   refuse.

   The same holds when neither side finished: an instrument that answered `NO_MEDIDO` — a timeout,
   a crash, a line nobody can parse — is a hole, not an absence. A row with a hole on either side
   is `MEDICION_NO_HECHA` and the gate exits `2`, because two sides that never measured cannot
   agree that nothing regressed. Both sides `NO_APLICABLE` is the other thing: a measurement of
   absence, and still green.
3. **An absence that the pull request fills is a surface the pull request creates.** When an
   instrument was `NO_APLICABLE` in base — "nothing of mine to measure" — and is `APLICABLE` in
   head, every finding on that new surface is the pull request's: the row is `SUPERFICIE_NUEVA`,
   `atribuible: true`, and the gate exits `1`. A hole is not the same thing: a base that answered
   `NO_MEDIDO` never measured, so its findings may predate the change and the row stays
   `SIN_BASE_MEDIDA` with attribution withdrawn — green by default, because a pull request that
   adds the first module of a new language should not be taxed for having no history. A gate over
   a frozen route asks for `--estricto-base` and gets `2` on exactly that row instead of a guess.
   The strict column can only add severity — `validar_notas` refuses a `rc_estricto` below the
   note's `rc` or equal to `0`, so a flag that exists to withdraw greens cannot sign one.
   Without the surface branch, adding the first TypeScript file next to a diverging Python port
   would read as `SIN_REGRESION`. <!-- defecto: corrida 46076223056 ·
   arreglo: corrida 46076838093, `REGRESION` RC 1 con `SUPERFICIE_NUEVA` publicado en el PR -->
4. **A delta produced by different bytes is not about the pull request.** If an executor's
   `version`, `huella` or `procedencia` moved between the two receipts, the row is
   `DELTA_NO_ATRIBUIBLE` and contributes nothing either way. Bumping an instrument is therefore
   never silently green: `2`. Divergence needs two identities to diverge: a side that never ran
   publishes none, so the identity of a `NO_APLICABLE` side is not compared.
5. **Only then** the multiset difference of the identity lists: `nuevos` (in head, not in base)
   exits `1`; `resueltos` (in base, not in head) is reported and never fires the gate; nothing new
   exits `0`.

| code | meaning |
|---|---|
| `0` | `SIN_REGRESION` — no finding in head that was not in base |
| `1` | `REGRESION` — at least one new finding, named, including findings on a surface this PR created |
| `2` | `PERDIDA_DE_MEDICION`, `MEDICION_NO_HECHA` or `DELTA_NO_ATRIBUIBLE` — the comparison stopped being about the PR; also `SIN_BASE_MEDIDA` under `--estricto-base` |
| `3` | the receipt could not be read as a receipt: seal, laws or schema |
| `20` | bad invocation (a receipt path that does not parse) |

A finding that was already in base is not a regression, and a finding that appears because an
instrument got *stricter* is `DELTA_NO_ATRIBUIBLE` rather than a regression — the gate refuses to
attribute it and says why.

### A note is a promise that something reads it

The row notes and the exit codes used to be maintained in three places — the branch that wrote the
note, the loop that counted it, and the function that turned the count into a code — and one note
was in none of them. `SIN_MEDICION_EN_NINGUNA_DE_LAS_DOS` was written by the classifier, read by
nobody, and a delta whose only row carried it came out `0 SIN_REGRESION` while an instrument was
timing out; the summary built for an unreadable receipt was a hand-written list that had already
lagged the real one by a field.

`recibo.NOTAS` is now the only place those live. A note carries its counter, its exit code, its
precedence and the paragraph the pull-request comment shows; `comparar` builds the summary by
walking that table, and `salida_de_comparacion` reads the code off it. `_nota()` refuses to write a
note with no row, so a seventh note cannot be born without a reader, and `validar_notas()` refuses a
row that forgot a column or invented one — at import, not at read time. `render` no longer compares
a note against a literal: it asks the table for the paragraph, which is why an eighth note arrives
explained. The tests that walk the nine state pairs and the whole catalogue only witness what the
mechanism already enforces.

## The portable reader: `ceros-implicitos`

The four instruments audit *this* corpus and need four sibling clones to do it. The census needs
nothing: one tree, one standard library, no configuration. It answers a single question that
outlives the corpus — **where does a tree write a zero it never measured?** — and it answers it the
same way on a checkout it has never seen:

```
ceros-implicitos <árbol> [--json]              # the census, with its denominator
ceros-implicitos --base <base> <head> [--json] # the delta: what the change added
```

A finding is a `get(k, 0)` or an `k or 0`: a field that exists, counts zero, and is read
downstream as *clean*. A zero written by hand is not a measurement, it is an assertion, and the
consumer cannot tell the two apart. The census publishes `archivos`, `podados` and `ilegibles`
beside its findings because a `0` without a denominator does not say *none* — it says *not looked*.

Two copies of the same tree at different paths and depths census to the same bytes: where a tree
lives is the observer's property, what it writes is the tree's. Measured on two clones of one
Python service at depth one and three, and on the foreign trees this package was pointed at while
it was written — 36 files and 5 findings on one, 56 files and 10 on another, each difference in the
denominator explained by `podados` and none of it written.

### The gate is the difference of two censuses

A count is a diagnosis; a pull request needs a verdict. `--base` subtracts the two censuses by
**class** — file, key, shape — and never by line, because a refactor that moves a line has added
nothing and must not fail a job:

| code | meaning |
|---|---|
| `0` | `SIN_CEROS_NUEVOS` — the change adds no zero of a class the base did not already carry |
| `1` | `CON_CEROS_NUEVOS` — it does, and every new class is named with its file and its lines |
| `2` | the difference has no minuend or no subtrahend: `SIN_SUPERFICIE_EN_LA_BASE`, `SIN_SUPERFICIE_EN_HEAD`, `HUECO_DE_MEDICION_EN_*` |
| `20` | bad invocation — a path that is not a directory |

The hole outranks the finding here, unlike the single-tree census: if a side could not be read the
difference is unknown, and an unknown published as `0` is the false green the census exists to
refuse. A zero that moves from one file to another is a closure *and* an opening, because the file
is part of what the zero asserts. `--permitidos` accepts the classes someone has declared — a key,
or a whole expression for the `or 0` form that has no key to name — and applies to both sides. A
declaration that carries a comma inside, like a tally dictionary's `a.llamadas.get(k, 0)`, travels
through `--permitir` instead: one literal per flag, because a comma-separated list would split the
declaration into fragments that match nothing and publish a count that reads like a declaration.

Either channel compares the declaration as an *expression*, not as text: `ast.unparse` renders a
node one way (`d.get('k', 0)`) and the file may hold another (`d.get("k", 0)`), and both are the
same node. Paste the line as your editor writes it.

### Use it in your repository

It has no dependencies and no assumption about where it is imported from: installed into a clean
3.11 environment it runs from `/` under `env -i`, and the census of a foreign tree reproduces byte
for byte the digest produced from inside this repository.

<!-- INDICE: frontera-runner · publicado 0.2.12 · medido 2026-11-30 · https://pypi.org/pypi/frontera-runner/json -->

The index carries `0.2.12`, the tree this tag names: the tag push published it itself, over OIDC,
with no token stored anywhere. The comment above is not decoration: it is the dated measurement a
test reads, and no command in this file may resolve through the index while the index serves
something older than the manifest.

```bash
# the index, pinned: no clone, no URL, no token
uvx --from frontera-runner==0.2.12 ceros-implicitos .   # RC 1 · 3 zeros on ts-py-anchor-guard@b2897fe, cold, under `env -i`
# the wheel attached to the release, built from a clean export of the tag
uvx --from https://github.com/alexisromtz-lab/frontera-runner/releases/download/v0.2.12/frontera_runner-0.2.12-py3-none-any.whl \
    ceros-implicitos .     # RC 1 · 3 zeros on ts-py-anchor-guard@b2897fe, cold, under `env -i`
# or the tag itself
uvx --from git+https://github.com/alexisromtz-lab/frontera-runner@v0.2.12 ceros-implicitos .
```

All three lines need [`uv`](https://docs.astral.sh/uv/getting-started/installation/), and that is
the only prerequisite. Measured on 2026-11-28 on a stock macOS host with `env -i`, an empty `HOME`
and a cold cache, against the index wheel for `0.2.10` — the binary this tree does not
change: `uvx` resolves through the index and runs the census in **7.1 s**, RC `1`;
without `uv` the same line answers `uvx: No such file or directory`, RC `127`. `pip install
frontera-runner==0.2.12` works the same way, but it needs an interpreter the index accepts: the
`python3` that ships with macOS is `3.9.6` and the manifest asks for `>=3.11`, so there the
resolution is refused by name instead of failing later on a missing `tomllib`. The three paths carry
the same code — the index wheel and the release wheel differ in their ZIP metadata, not in a single
member — so installed from any of them the receipt declares the same `huella`. The `SHA256SUMS.txt`
attached to the release certifies the release asset, and only that asset: verifying an index
download against it answers a red that is not a defect.

The release asset is not uploaded by hand: [`publicar.yml`](.github/workflows/publicar.yml) builds
it from the tag and attaches it to the tag's Release in the same act that cuts the tag, and can be
dispatched for a tag that was cut before this existed. That is why the first line above is the
first line: on 2026-11-28 `0.2.4` had a tag and no Release, the asset answered `404`, and the
command the README opens with did not run.

The pin is a version for the same reason the workflow pins a tag: a census is evidence about the
tree that was measured, and nothing else. A tag publishes itself to the index on push
([`publicar.yml`](.github/workflows/publicar.yml), OIDC, no stored token) and refuses to publish
when the tag and the manifest disagree: the run is red and says what it is missing, and the index
never ends up carrying a version whose tree is not the one tagged. In this file `0.2.12` is the tree
that the tag `v0.2.12` and the workflow default below also name.

A tag that was cut before the publisher existed can still be published, because a tag cannot be
pushed twice and the index is where a stranger looks first: the workflow can be dispatched with the
tag as input. That is how the eight releases that had only ever existed as Release assets came
back. Measured on 2026-11-28, the index served `0.2.0` while this tree was at `0.2.8`, and a single
re-run of the failed publish for the tag put `0.2.8` on the index without touching a byte of the
tree. The same step refuses two cases by name instead of publishing through them: a version the
index already serves (`YA_SERVIDA`) and an index that does not answer (`NO_MEDIDO`). Neither a
republish nor a blind upload is something a version number can absorb.

The whole act — checkout with full history, the interpreter, the install, the base tree as a
worktree, the invocation — is published as a reusable workflow. Adoption is one reference:

```yaml
# .github/workflows/ceros.yml — pin the tag, not a branch
on: [pull_request]
jobs:
  ceros:
    uses: alexisromtz-lab/frontera-runner/.github/workflows/reusable-ceros.yml@v0.2.12
    with:
      excluir: "bench,tests"      # optional: declared scope, not a waiver
```

There is nothing to copy, so there is nothing that can silently diverge from the version that was
tested. If you would rather own every step, the same act spelled out is five lines of YAML:

```yaml
on: [pull_request]
jobs:
  ceros:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - run: python -m pip install --quiet "git+https://github.com/alexisromtz-lab/frontera-runner@v0.2.12"
      - run: git worktree add --detach /tmp/base "${{ github.event.pull_request.base.sha }}"
      - run: ceros-implicitos --base /tmp/base .
```

The zeros that predate the pull request are not a problem and not a waiver: the base tree is the
minuend, so they subtract themselves and the gate measures only what the pull request adds. Nothing
has to be declared on day one. What a tree sometimes does need is a declared *scope* — if it keeps
tally dictionaries over a benchmark population, `--excluir bench` measures the product surface and
says so out loud, which is not the same as excusing by name. The other form is a declared *class*: a
tally dictionary that legitimately starts at zero inside product code is excused by name —
`permitidos:` for a key, `permitir:` for a whole expression, one per line, written the way the file
writes it.

### Or as a step whose receipt the next step can read

[`reusable-ceros.yml`](.github/workflows/reusable-ceros.yml) is a whole job: it publishes a check,
not an object. The same act is also a composite step at the root of this repository, for the caller
that wants the census *after* the gate has run:

```yaml
- uses: alexisromtz-lab/frontera-runner@v0.2.12
  id: ceros
  with:
    base: /tmp/base            # optional: a base tree you materialised yourself
    excluir: "bench,tests"     # optional: declared scope, not a waiver
# later steps, same job:
- run: echo "censo: ${{ steps.ceros.outputs.censo }} · rc: ${{ steps.ceros.outputs.rc }}"
```

Three things this step does that the workflow cannot. It installs nothing: the module runs from the
action's own tree through `PYTHONPATH`, so there is no `pip install` and no version to resolve over
the network. It writes the canonical census to `$RUNNER_TEMP/ceros.json` and publishes the path as
an output, so a later step cites the object instead of re-measuring it. And it **fails with the
binary's own code** — `0` without new zeros, `1` with one, `2` when a side could not be read — so
`continue-on-error: true` is the only way to read `rc` without stopping the job, and a step that
always passes is not a guard.

The step does not build the base tree for you: `--base` takes a **path**, so the caller materialises
the worktree with the event's base as it does today. That is one degree of freedom fewer and one
way fewer for the two to disagree.

[`tests/test_action.py`](tests/test_action.py) reads that file the way a stranger would: every input
must be a flag `ceros.py` actually accepts, every `run:` step must declare its `shell`, every
`IN_*` the script uses must be declared in `env:` (an undeclared one arrives empty and censuses
nothing), the exit code must propagate, and the file the step writes must be **byte identical** to
what the binary answers on the same tree. Measured on 2026-11-30: the two censuses match byte for
byte, and the five mutations that this paragraph would otherwise only promise — an input without a
flag, a `|| true`, an undeclared `IN_BASE`, a step without `shell`, a hardcoded `exit 0` — each turn
the suite red.

### Measured on somebody else's repository

Four repositories that are not this one run the gate on every pull request, all through the
one-line reference and without touching their governed `ci.yml`:
[fiber-ast-lint](https://github.com/alexisromtz-lab/fiber-ast-lint) (declared scope `bench,tests`),
[protocol-core](https://github.com/alexisromtz-lab/protocol-core) (no scope at all — its five
pre-existing zeros subtract themselves),
[git-complement-audit](https://github.com/alexisromtz-lab/git-complement-audit) (two declared
tallies, `roots.get(oid, 0)` and `roots.get(peeled, 0)`, where zero is the identity of a `max`; the
`or 0` that could equally mean *not measured* is deliberately left undeclared and published as
`permanecen 1`) and
[ts-py-anchor-guard](https://github.com/alexisromtz-lab/ts-py-anchor-guard) (all three zeros named
one by one — a counter, a remainder inside a test, and a policy default where zero is the strictest
possible tolerance — so the delta publishes `permanecen 0`).

Green on a clean pull request — `SIN_CEROS_NUEVOS`, RC 0, `nuevos 0`, `permanecen 2` (two call
tallies that predate the branch and subtract themselves):
[runs/46106495910](https://github.com/alexisromtz-lab/fiber-ast-lint/actions/runs/46106495910).

Red on a probe added on purpose — a module with `d.get("saldo_pendiente", 0)` — while the rest of
that repository's checks stayed green:
`CON_CEROS_NUEVOS`, RC 1, `nuevos 1`, and the finding named by file, key, shape and line:
[runs/46106593465](https://github.com/alexisromtz-lab/fiber-ast-lint/actions/runs/46106593465).

Those two runs are the five-step form. The reusable workflow was falsified the same way rather than
assumed equivalent: the one-line PR went green reporting `permanecen 2` (it subtracted a real base,
it did not skip the delta), and a probe through the same one line went red with
`nuevos 1` and the offending row:
[runs/46120591144](https://github.com/alexisromtz-lab/fiber-ast-lint/actions/runs/46120591144).

A green that never turns red has not shown that it measures, so both directions are published — for
the copy and for the reference.

The third consumer is the one that found the last defect. In `git-complement-audit` a declaration
copied from the source file —`registro.get("saldo", 0)`— left the gate red, because the node was
compared as `ast.unparse` renders it, `registro.get('saldo', 0)`, and the delta table never prints
the expression to copy. `0.2.6` compares the declaration as an expression, so both spellings
excuse and a declaration that merely looks alike still does not: green through the reference at
[runs/46161720615](https://github.com/alexisromtz-lab/git-complement-audit/actions/runs/46161720615),
and the four-cell matrix — undeclared `1`, source spelling `0`, `ast.unparse` spelling `0`,
look-alike `1` — measured on that tree before the pull request.

Those four cells no longer live only in that log. They are a case in this project's own suite,
`test_las_cuatro_celdas_de_una_declaracion`, with the falsifier that would catch the regression:
compare declarations by raw text and the source-spelling cell falls back to red. The contract
survives a change to `_forma` without needing a fifth repository to re-measure it.

## The wheel is two objects: the members and the container

Two artifacts of one release answer `200` and disagree. Measured on 2026-11-28 on the 0.2.8
release, the wheel the index serves carries digest `3196bf4c…` and the asset attached to the
release of that version carries `ad9e7936…`. The fifteen members of the two files are byte for byte
the same file: same names, same per-member SHA-256, nothing added, nothing missing. The containers
differ because the index re-packaged the ZIP — a header, a timestamp, an ordering — and not one
executable byte moved.

`sha256sum -c SHA256SUMS.txt` hashes the outer file, so it calls that pair *different*. The red is
not a finding, it is the shape of the question: a container digest measures packaging, and the
artifact is judged by packaging it never promised to preserve. What a team does with a red that
never clears is turn the check off — and a supply-chain check that has been turned off is the one
that was supposed to catch substitution.

That red cleared on `0.2.12` without anybody turning the check off: the fix was to make the build a
function of the commit, so the container stops being a property of the hour. Measured on
2026-11-30 against the three public sides of the release, `sha256(manifiesto) = sha256(release) =
sha256(indice) = cd93c24be02bfa714fd870245617d87af454b22df97fa5dfd5aa358114648006`. The measurement
is a program, not a session: `.github/scripts/paridad_indice_release.py <tag>` fetches the asset the
release names, the bytes the index serves through
`https://pypi.org/pypi/frontera-runner/<version>/json`, and hashes what arrives rather than the digest
each side publishes about itself. RC `0` is the three-way equality, `1` a difference (each side named
with its own digest), `2` `NO_MEDIDO`. It was exercised on the version that was born without it:
`paridad_indice_release.py 0.2.11` answers RC `1` and names `manifiesto=release=e93b0b31…` against
`indice=7ecd2c6a…`.

Two things a green here still does not say. The equality is about *this* release: a tag cut before
the clock was in place keeps its two containers, and this reader would report it red forever, which
is the truth about that tag. And the member check above is not retired by the container check — a
green `sha256sum -c` says the index served the file the release published, while `frontera-runner
paridad` says the fifteen members survived whoever repackaged it. The first is a promise about a
file, the second about the code inside it.

```
frontera-runner paridad <rueda_del_indice> <rueda_del_release> [--json]
```

The verdict is taken member by member, by name, over the SHA-256 of the bytes each member holds.
The two container digests are published in the table because they are the reason the question was
asked, and they decide nothing.

| code | meaning |
|---|---|
| `0` | `MISMO_CODIGO` — every member on one side is on the other with the same bytes |
| `1` | `DIVERGE` — and each altered member is named with both digests, each member that lives on only one side with the side it lives on |
| `2` | a hole: `NO_ES_RUEDA_EN_*` (not a ZIP), `MIEMBRO_ILEGIBLE_EN_*` (a member whose bytes cannot be read, so its identity is unknown), `MIEMBRO_REPETIDO_EN_*` (the same name twice: what the wheel serves then depends on the reader that unzips it), `SIN_MIEMBROS_EN_*` (nothing to subtract) |
| `20` | bad invocation — a path that is not a file, or not two wheels |

The hole outranks the difference, as it does in the delta census: if one side could not be read, a
difference between the sides may be the hole itself, and publishing that as `DIVERGE` would name
the wrong subject. A repeated member name is a hole even when both copies carry the same bytes.
Neither path is published anywhere in the object: where the two files were downloaded to is the
observer's property, and what they contain is the artifact's — the same reason the census of a tree
does not carry the tree's path.

Both directions were measured on the released pair before this paragraph was written. The two
artifacts as served: `MISMO_CODIGO`, `15` common members, `15` equal, `0` altered. A copy of the
release wheel rebuilt with one byte changed inside one member: `DIVERGE` naming that member alone,
`14` equal of `15`, two container digests that say nothing. The suite keeps both cells — with a
fixture whose ZIP dates move so the containers *must* differ — so the red that must not appear and
the green that must not appear are each read by a test.

On the 0.2.11 pair (2026-11-30) the cause was neither the index nor the members: `publicar.yml`
compiled the wheel in two separate jobs, and a ZIP records the hour it was written, so the two
containers carry the same sixteen members — same CRCs, same sizes — and differ by two seconds in
their headers (`03:30:26` against `03:30:28`). 0.2.11 is the last release where that can happen:
both jobs now export `SOURCE_DATE_EPOCH` from the commit the tag names (`git log -1 --format=%ct`),
which makes two builds of one commit the same bytes — measured twice, two seconds apart,
`f7ae163e…` on both — and `tests/test_publicar.py` goes red if a job that compiles stops declaring
that clock, or computes it without publishing it to `$GITHUB_ENV`. The index remains free to
re-package, which is why `paridad` reads members and not containers.

## The age partition travels with the audit row

`git-complement-audit` dates every row it reports by the newest ref tip whose tree still holds that
path with that content, and partitions the refs into `<= 30 d`, `31–90 d`, `> 90 d`. A raw count of
"refs outside `HEAD`" invites the answer *those are old branches from years ago*, which is not an
answer to *what is still moving*. The composite receipt carries the partition:

```
paths_fuera_de_head=1 · blobs_fuera_de_head=1 · refs=2 · refs_vivas_30d=2 · refs_recientes_90d=0
· refs_inactivas=0 · refs_sin_fecha=0 · filas_vivas_30d=1 · filas_recientes_90d=0
· filas_inactivas=0 · filas_solo_historia=0 · estratos_reconcilian=sí
```

When the instrument does not publish the partition, those keys are `NO_MEDIDO` — never `0`.

### Five trees nobody here owns: the count is not a constant

A census that returned the same number for every tree would be a constant, not a measurement. So the
first thing measured once the census ran cold was whether it discriminates. Five shallow clones,
none of them ours, `ceros-implicitos` from the `0.2.4` release asset, 2026-11-28:

| tree | `.py` files | findings | per 100 files |
|---|---|---|---|
| `pallets/click@08b803c` | 91 | 4 | 4.4 |
| `huggingface/smolagents@474bb33` | 72 | 3 | 4.2 |
| `psf/requests@3c7baaa` | 37 | 2 | 5.4 |
| `python-attrs/attrs@af29c2a` | 58 | **0** | 0.0 |
| `django/django@c896b3e` (`django/` + `tests/`) | 2921 | 21 | 0.72 |

The zero is the row that matters. It is not a miss: `attrs` has no `.get(…, 0)` and no `… or 0` in
its `src`. The three that fire do so on statements that do hide a zero, checked by reading them:
`widths.get(idx, 0)` seeds a running maximum in `click/formatting.py:19`, and
`o.seek(current_position or 0)` in `requests/utils.py:221` turns an unknown position into "start of
file" — a real ambiguity in the original, found by the census and not by its tests.

This is also the honest size of the claim. Three or four loci per hundred files is a reading of
where a tree writes a zero it did not measure, not a bug count: the census names the line and the
expression, and says `NO_MEDIDO` about the cardinality it cannot see.

Fifty times as many files do not carry fifty times the findings: the density falls by an order of
magnitude, to less than one locus per hundred files. File count and review intensity move together
in these five subjects and this measurement does not separate them, so the honest reading is that
the density is not a constant — not that django is cleaner *because* it is large.

### What it costs, and what it does with a file it cannot read

Same artifact, `ceros-implicitos <tree> --json`, CPU read from `time -p`, 2026-11-28:

| tree | files | cpu | wall |
|---|---|---|---|
| `psf/requests` | 37 | 0.20 s | 0.87 s |
| `python-attrs/attrs` | 58 | 0.26 s | 1.30 s |
| `huggingface/smolagents` | 72 | 0.39 s | 0.51 s |
| `pallets/click` | 91 | 0.40 s | 0.80 s |
| `django/django` | 2921 | 5.55 s and 6.32 s | 9.61 s and 24.62 s |

Two runs on django cost the same CPU and wildly different wall time — 9.6 s against 24.6 s on a
machine that was running other work. Wall is what the host is doing; CPU is what the census costs.
Those two runs produced byte-identical JSON, and so did the `uvx` invocation, so the output is a
function of the tree and not of how it was started.

Cost is linear in files: `cpu ≈ 0.19 s + 2.0 ms × files` predicts django's 5.94 s and misses the
smallest subject by 60 ms. Ten thousand files is about 20 s of CPU.

`django` also answers the last obvious question. `archivos` counts the files that were parsed; the
files that could not be parsed are named, with their reason, instead of vanishing into the total:

```
"archivos": 2921,
"ilegibles": [{"archivo": "tests/test_runner_apps/tagged/tests_syntax_error.py", "error": "SINTAXIS"}]
```

That is django's own deliberately broken test fixture. A census that silently dropped it would be
publishing a denominator it did not measure.

One of those reasons was missing until `0.2.8`, and a tree nobody here owns found it. `pylint` ships
`tests/functional/i/implicit/implicit_str_concat_latin1.py`, whose first line declares
`# coding: latin_1`. The census opened every file as UTF-8, so that file raised `UnicodeDecodeError`
*inside* the walk and the whole run died with a traceback and the interpreter's exit code `1` — the
code this repository reserves for "found something", delivered by a crash on a file the census had
not even read. That is a failure of the calculation dressed as a result. From `0.2.8` the census
reads a source the way the importer reads it — `tokenize.open`, honour the cookie, then decode — so
the latin-1 file is censused rather than skipped, and a file that genuinely cannot be decoded is
named `CODIFICACION` in `ilegibles` and pins the run at `2` like every other hole. The two cases
stay apart on purpose: a bad cookie is `SINTAXIS`, an undecodable body is `CODIFICACION`.

A file that cannot be parsed pins the run at `2` until it leaves the declared scope, because a hole
is not a clean sheet. `--excluir` is how a tree declares that scope, and it names files as well as
directories: `--excluir tests_syntax_error.py` leaves out the one fixture and keeps the other 2921
parsable files, where excluding its directory leaves out three parsable files to remove one. What
was neither read nor parsed is published in `podados`, so a denominator that shrank says so.

How many files a tree yields is a property of the tree *and of the interpreter that walks it*.
django's 2922 `.py` files leave 1 unreadable under 3.14 and 6 under 3.11 — the extra five are
syntax the older runtime does not know. So the census names its observer: `interprete` travels in
the JSON and on the summary line, which is what keeps `SINTAXIS` from blaming the tree for a
decision the runtime made. Two censuses of one tree under different runtimes are different objects
and no longer compare equal.

### The same doctrine, one instrument short

`frontera-runner` is the boundary between four instruments and a tree nobody here owns, so it has to
report an instrument that cannot read the tree instead of averaging it away. `streamlit/streamlit`
—10 364 files, `04884fb`, 2026-11-28, `env -i`, four instruments composed by `uvx --from … --with …`
and nothing else on the machine— made exactly that visible:

| instrument | state, 0.2.5 | reason |
|---|---|---|
| `git-complement-audit` | APLICABLE | ran, 0 findings |
| `test-ordinal-ratchet` | APLICABLE | ran, 0 findings |
| `ts-py-anchor-guard` | NO_APLICABLE | `SIN_MANIFIESTO_DE_ANCLA` — it measures declared anchors, and this tree declares none |
| `fiber-ast-lint` | `NO_MEDIDO` | `FALLA ANALISIS e2e_playwright/compilation_error_dialog.py: SyntaxError` |

Receipt seal `sha256:bee1106d…`. The last row is the boundary failing, and it took a second
measurement to see it. `fiber-ast-lint` answers `4` when it measured and will not certify, and its
payload says how much it did read. Run on its own, with the published wheel, on two trees nobody
here owns:

| tree | exit | files read | sites | findings | files it could not parse |
|---|---|---|---|---|---|
| `psf/black` `573c81e` | 4 | 449 | 474 | 3 | 6 |
| `PyCQA/pylint` `c85c638` | 4 | 2 495 | 1 829 | 3 | 44 |

`reconcilia` and `certifica` are both `true` in those payloads: the instrument's accounting closes,
and what it withholds is a signature over a census with a hole in it. So `4` is neither a zero nor an
absence — it is a measurement that names what it could not read. `0.2.5` mapped that one code to
`NO_MEDIDO` and returned before parsing stdout, which turned 2 495 files and 3 findings into a hole
whose only evidence was a truncated stack of `SyntaxError` lines. That loss was ours, and
[`fiber-ast-lint#7`](https://github.com/alexisromtz-lab/fiber-ast-lint/issues/7) — filed against the
instrument — now carries the correction rather than the accusation.

From `0.2.6` —and `0.2.8` keeps— the boundary reads the payload anyway: the row stays `APLICABLE`, `razon` starts with
`CENSO_PARCIAL`, the denominator gains `sin_certificar`, and the markdown names the files that could
not be parsed. A partial census never comes out green — `0` still means the census closed — but its
numbers survive their hole, which is what `ceros-implicitos` already did with django's broken
fixture. On this same `streamlit/streamlit` tree at `04884fb`, measured with this revision, the
answer stops being `NO_MEDIDO` and becomes 9 findings for `fiber-ast-lint` plus 1 declared unread file.

`ceros-implicitos`, above, is the same doctrine already implemented: django's unparsable fixture
becomes an `ilegibles` entry and the other 2 921 files are still counted. Two instruments, one
doctrine, and the difference between them is measurable — which is the only reason it can be fixed.

The other direction is also measured. `torproject/stem` —483 files, 219 of Python, `d5012a1`,
2026-11-28, same four instruments, seal `sha256:f6a801f6…`— fills three of four: 3 applicable, 0
`NO_MEDIDO`, and `fiber-ast-lint` returns 9 candidates. Before 0.2.4 that same tree answered
`NO_MEDIDO` for the whole census because one module-scope candidate carried an empty `qualname`;
the instrument's own token for that scope is `<modulo>`, and that is what the boundary now accepts
instead of discarding nine rows over one unnamed field.
### Ten repositories nobody here owns, one table

Counting is where a boundary lies without knowing it. This frontier decided whether a suite existed
by looking at the file's name, and `tests/tests_tqdm.py` is not `test_*.py`. So `tqdm/tqdm` —68
modules of Python, 21 files under `tests/`— was refused as `SIN_ARCHIVOS_DE_PRUEBA`: a zero of the
walk read as a zero of the subject. From `0.2.7` the walk counts a test file by naming **or** by
living under a directory called `test`, `tests` or `__tests__`, and it publishes the disagreement
when the instrument it admitted then answers "no subject". Ten trees, `env -i`, four instruments
composed by `uvx --from … --with …`, one wheel built from the tree this tag names, 2026-11-28:

| tree | `.py` | test files | `fiber-ast-lint` candidates | files it could not parse | `test-ordinal-ratchet` | RC | seal |
|---|---|---|---|---|---|---|---|
| `PyCQA/pylint` `c85c638` | 2 537 | 1 411 | 3 | 44 | APLICABLE | 1 | `sha256:9f7da014…` |
| `scrapy/scrapy` `d2052b8` | 557 | 337 | 5 | 0 | APLICABLE | 1 | `sha256:488ed09e…` |
| `celery/celery` `acb1428` | 459 | 196 | 1 | 0 | APLICABLE | 1 | `sha256:6f54d2ff…` |
| `psf/black` `573c81e` | 455 | 398 | 3 | 6 | APLICABLE | 1 | `sha256:2fea5832…` |
| `pallets/flask` `49943b5` | 83 | 48 | 1 | 0 | APLICABLE | 1 | `sha256:03b970c3…` |
| `paramiko/paramiko` `0e9ccb9` | 70 | 24 | 0 | 0 | APLICABLE | 0 | `sha256:0a56d5dc…` |
| `tqdm/tqdm` `9cf5a12` | 68 | 21 | 0 | 0 | `NO_MEDIDO` | 2 | `sha256:448a2dbe…` |
| `encode/httpx` `e347fb5` | 60 | 37 | 1 | 0 | APLICABLE | 1 | `sha256:ecdf379b…` |
| `python-attrs/attrs` `af29c2a` | 58 | 32 | 10 | 0 | APLICABLE | 1 | `sha256:d638a880…` |
| `psf/requests` `3c7baaa` | 37 | 15 | 4 | 0 | APLICABLE | 1 | `sha256:14f78bf5…` |

4 384 modules, 2 519 test files, 28 candidates, 50 files no parser could read, and one row that says
`NO_MEDIDO` instead of a comfortable green. Two of those rows are the previous section arriving from
the other side: `pylint` and `black` keep their 44 and 6 unread files **and** their findings, which
`0.2.5` would have thrown away.

The `tqdm` row is the one worth reading twice. The hypothesis was that the frontier would now hand
the suite over and get a count; the measurement says the instrument reads `test_*.py` and answers
`RC 2: no file matches `test_*.py` under /tmp/rep/tqdm_tqdm (no subject, no zero)`. The instrument
declines honestly, and the frontier no longer translates that decline into "this repository has no
tests, all good": the row is `NO_MEDIDO` with `SUJETO_CONTRADICHO` — 21 test files counted, none
seen — and the receipt leaves at `2` (`HUECO_DE_MEDICION`) instead of `0`. One blind spot moved from
our counter to their selector, and this time the hole is named at the point where it happens.

The table above was measured with a wheel built from the tree, not with the published one, so it is
worth saying which half of it reproduces. The **file** does not: `uv build` on the same tree gives
`sha256:bf2c673f…` and the Release asset is `sha256:da2edec6…`, because a wheel carries the build's
timestamps. The **receipts** do: the ten trees above, censused again from the wheel attached to that
release under `env -i`, produce ten files that are `cmp`-identical to the ten the local wheel
produced — seals included, so this is not a table that only reproduces on the machine that wrote it.

### Ten more, and the two zeros are measured ones

Same published wheel, same `env -i`, same four instruments, ten trees picked for shapes the first
ten did not have: a project that ships thousands of test modules (`pydantic`), a suite whose tests
are the product (`sqlalchemy`), a test framework auditing itself (`pytest`). CPython 3.14.0 here,
because `uvx` resolves it and nothing here pins otherwise:

| tree | `.py` | test files | `fiber-ast-lint` candidates | files it could not parse | `test-ordinal-ratchet` | RC | seal |
|---|---|---|---|---|---|---|---|
| `pydantic/pydantic` `6449f80` | 3 163 | 3 096 | 9 | 0 | APLICABLE | 1 | `sha256:021469d6…` |
| `fastapi/fastapi` `05e6df7` | 1 233 | 676 | 6 | 0 | APLICABLE | 1 | `sha256:df9b6489…` |
| `sqlalchemy/sqlalchemy` `9c88919` | 678 | 346 | 19 | 0 | APLICABLE | 1 | `sha256:39bce3df…` |
| `HypothesisWorks/hypothesis` `3beed83` | 464 | 338 | 8 | 0 | APLICABLE | 1 | `sha256:44315352…` |
| `python-poetry/poetry` `3cc663a` | 412 | 241 | 8 | 0 | APLICABLE | 1 | `sha256:b7b43c11…` |
| `tox-dev/tox` `6aa26c8` | 274 | 140 | 0 | 0 | APLICABLE | 0 | `sha256:aca42a05…` |
| `pytest-dev/pytest` `98b6887` | 274 | 125 | 2 | 0 | APLICABLE | 1 | `sha256:3463beea…` |
| `aio-libs/aiohttp` `34cd9be` | 173 | 84 | 7 | 0 | APLICABLE | 1 | `sha256:1499783b…` |
| `pallets/click` `08b803c` | 91 | 59 | 0 | 0 | APLICABLE | 0 | `sha256:3eefa6cc…` |
| `encode/starlette` `c150aac` | 84 | 35 | 1 | 0 | APLICABLE | 1 | `sha256:13b46846…` |

6 846 modules, 5 140 test files, 60 candidates, and **zero** files no parser could read. Eight rows
leave at `1` and two at `0` — `tox-dev/tox` and `pallets/click` — and those two are the reason the
table is here. A frontier that only knows how to find something is a detector of activity, not of
absence: `click` has 91 modules and 59 test files, none of them in the four shapes, and the receipt
says exactly that, sealed. Twenty trees now, and the second ten are not more of the first: the first
ten had 50 unread files between them, these ten have none.

One row moved for a reason worth naming. `aiohttp` is the only tree where `test-ordinal-ratchet`
leaves at `1`, and its four findings are test **names**: `tests/test_web_functional.py` carries
`test_100_continue_custom` and three siblings. A name that opens with digits is an ordinal that
sorts before every other test in its module, which is the class that instrument exists to see. A
finding about a tree we do not own, published unedited, not a defect we are quietly fixing.

And the first table's `44` deserves the same reading, because a number without its meaning is
decoration. Measured with `ast.parse` under CPython 3.11, 60 files under `PyCQA/pylint` fail to
parse, and **every one of them lives under `tests/` or `doc/data`**: `tests/functional` 49,
`doc/data` 6, `tests/regrtest_data` 3, `tests/input` 1, `tests/reporters` 1. That is code whose job
is not to parse. The census is right to count them as unread and right not to call them a finding;
whether a tree's deliberately-broken fixtures are subject or matter is a scope decision this
frontier has not taken, and taking it silently would be the same defect as reading a zero as a
count.

### The boundary: 4 of 11 shapes of an unmeasured zero

The two rules are narrow on purpose — a `get` whose second argument is a zero literal, and an `or`
with a zero among its values — and a narrow rule that is not published reads as a clean tree. Eleven
ways of writing the same zero, one per file, censused as a tree (`tests/test_limite_del_censo.py`
builds them and the suite fails if this table and the instrument diverge):

| shape | seen as |
|---|---|
| `d.get("k", 0)` | `GET` |
| `x or 0` | `OR` |
| `x or 0.0` | `OR` |
| `d.get("k") or 0` | `OR` |
| `d.setdefault("k", 0)` | — |
| `0 if k not in d else d[k]` | — |
| `if k not in d: d[k] = 0` | — |
| `collections.defaultdict(int)` | — |
| `collections.Counter()` | — |
| `d.get("k", CERO)` where `CERO = 0` | — |
| `d.get("k", False)` | — |

A tree written entirely with the six middle shapes censuses to `0` findings and exits `0`, and the
exit code cannot tell you why. So the count is only readable next to the list: **0** means one of
two things — nothing there, or nothing among these four shapes. `False` is the seventh silent one
for a different reason: it is not a number here, and `es_cero` says so.

Widening this is a decision with its own measurement — how many `setdefault` and `defaultdict` sites
exist in trees we do not own, and how much noise each one adds — not a free extension of scope. The
count above is what the instrument claims today.

### How much is behind the wall

The question after "you do not look" is "how much is there". Counted with an independent `ast.walk`
over the same five trees — `django/` + `tests/` alone is 2921 parsed files — the census sees 30
loci, and the shapes it does not look at hold roughly this. The classifier is one `isinstance`
predicate per row, dated 2026-11-28 against the same five clones, so it is re-countable by reading
the rows:

| shape not looked at | candidates in the five trees |
|---|---|
| `get(k, <name>)` where the name is a zero | **0** |
| `setdefault(k, 0)` | 4, all in django |
| `Counter()` (a missing key already reads as a zero) | 4, all in django |
| `<expr> if <cond> else 0` with a zero on one side only | 14 — 9 in django, 5 in smolagents |

The zero in the first row is the one worth defending. Those five trees write 591 `get` defaults that
are not a literal zero — 178 `{}`, 81 `''`, 75 names, 42 `[]`, 31 `False`, 24 attributes, 21 `None`,
33 calls (`set()`, `Q()`, a nested `.get(...)`) — and not one of them is a zero: there is no
`get(k, int())`, and every name is either a real value or a sentinel (`UNSET`, `NOT_PROVIDED`,
`model_name`). A rule that chased named defaults would add candidates to 591 sites and find nothing.

The twenty-two that remain sit against the 30 the instrument names, and the largest group is the
least convincing: `1.0 / rate_limit if rate_limit else 0.0` is a declared rate for a disabled
feature, not a zero standing in for a measurement. `1 if feature else 0` counted 47 more until they
were read — they are booleans written as integers, and they are not this pathology at all.

So the boundary stays where it is, and now it says why: the wall is low, and most of what is behind
it is not what the tool is for. This is the measurement that would have changed the decision, and it
says no.

### The same wall, twenty trees, every count carrying a path

Five trees, and a per-row `isinstance` classifier written for the occasion. Same day, wider: twenty
trees a Python team actually installs (`pylint`, `black`, `tqdm`, `requests`, `scrapy`, `celery`,
`httpx`, `flask`, `attrs`, `paramiko`, `aiohttp`, `starlette`, `sqlalchemy`, `pydantic`,
`hypothesis`, `pytest`, `poetry`, `fastapi`, `tox`, `click`), counted by
`python -m frontera_runner.ampliacion <tree> --muestras 3` under CPython 3.14.0. None of the twenty
is ours. `ampliacion` walks the same domain as the census, with the same exclusions, and publishes
three `archivo:línea` samples per shape, because a count with no path is a number nobody can check:

| | twenty trees |
|---|---|
| files censused | **11 223** |
| files pruned by the contract | 30 |
| files that could not be read | 51, all `SINTAXIS` (deliberately broken fixtures) |
| findings the census does see | **186** — 79 `get(k, 0)`, 107 `x or 0` |

| shape the census does not look at | sites | trees |
|---|---|---|
| `0 if c else x`, `x if c else 0` | **276** | 17 of 20 |
| `Counter()` | 43 | 8 of 20 |
| `defaultdict(int)` | 19 | 8 of 20 |
| `if k not in d: d[k] = 0` | 13 | 9 of 20 |
| `d.setdefault(k, 0)` | 3 | 2 of 20 |
| `d.get(k, CERO)` with `CERO = 0` in the same file | **0** | 0 of 20 |
| | **354** | |

The census sees 186 of the 540 zero-sites these twenty trees contain — 34.4 %. The last row is the
one that pays for the others: across 11 223 files there is not one `get` whose default is a name
bound to a zero in the same file, which is the shape a text-level rule would chase and a naive
matcher would burn on. The five-tree count said `0` too; the zero now stands over 11 223 files and
twenty independent codebases instead of five.

### 354 is an upper bound, and the reading says why

A ternary with a zero on one side is not automatically a zero standing in for a measurement. Reading
all 276 by what sits on the *other* side:

| other side | sites | share | one example |
|---|---|---|---|
| `None` | 88 | 31.9 % | `tox` `tests/test_provision.py:711` · `0 if 'install' in request.run_id else None` |
| `1` | 60 | 21.7 % | `pylint` `pylint/graph.py:330` · `1 if isinstance(node, str) else 0` |
| a call | 36 | 13.0 % | `pylint` `tests/functional/u/use/use_implicit_booleaness_not_len.py:89` · `len(l) if l else 0` |
| a name | 26 | 9.4 % | `pylint` `tests/functional/ext/consider_refactoring_into_while_condition/…py38.py:11` · `a if a == 10 else 0` |
| another number | 22 | 8.0 % | `celery` `t/integration/test_group_chains.py:76` · `2 if level == failed_level else 0` |
| an arithmetic expression | 18 | 6.5 % | `pylint` `pylint/lint/report_functions.py:61` · `0 if total == 0 else float(mod_total * 100) / total` |
| an attribute | 11 | 4.0 % | `celery` `celery/beat.py:934` · `conf.broker_connection_max_retries if conf[retry_setting] else 0` |
| a signed number | 6 | 2.2 % | `hypothesis` `tests/cover/test_datetimes.py:499` · `0 if value.fold else -1` |
| a subscript | 5 | 1.8 % | `hypothesis` `tests/conjecture/test_shrinker.py:637` · `node1.constraints['shrink_towards'] if node1.type == 'integer' else 0` |
| anything else | 4 | 1.4 % | `sqlalchemy` `test/orm/test_merge.py:1487` · `0 if load.noload else 1 if merge_persistent.merge_persistent else 2` |

Half the mass — 148 of 276, **53.6 %** — is not this pathology at all: `0 if c else None` is a
sentinel pair, and `1 if c else 0` is a boolean written as an integer. Of the remaining 128, the
largest group is a real value with a declared zero fallback (`len(l) if l else 0`), which a reader
would call correct code more often than not. So **354 is an upper bound on the wall, not a count of
defects**, and widening the census to the ternaries would add three or four sites per finding while
making every one of them arguable.

Two trees make the point better than the aggregate. `tox` looks clean by the census — 1 finding over
274 files — and holds 97 sites in the shapes it cannot see: the tree that reads cleanest is the
densest behind the wall. `fastapi` is 1 233 files with 0 findings and 10 muted sites, `attrs` is
0 and 0, `starlette` is 0 and 1: three of twenty trees have nothing for the census to say.

Line-grep would have gotten all of this wrong. `tox` counted 95 zero-ternaries and `grep 'else 0'`
found 4, because the ternaries span lines and half of them read `0 if … else …` with the zero in
front. Every number above comes from `ast`, and the samples are printed by the same walk that
counts them, so the count and its evidence cannot drift apart.

The decision is still **not taken**. What changed is what a decision would cost: to move the census
from 34 % to 100 % of the zero-sites in these twenty trees it would have to publish 354 candidates,
at least half of which are not this defect, and lose the property that a finding is a defect by
construction.

## Measured, on four hand-built subjects

Every number below comes from running the four real instruments from their own checkouts
(`--raiz /Users/marlene`), twice per subject, on 2026-11-27. The subjects were deleted afterwards.

| subject | surface | rc | states | Markdown | two runs |
|---|---|---|---|---|---|
| `fs-a` — TS + Python + tests, and one branch left outside `HEAD` | 6 files · py 3 · tests 2 · ts 1 | `1` | 4 applicable, 1 with findings | 3 175 B | byte-identical |
| `fs-b` — the same tree, nothing outside `HEAD` | 6 files · py 3 · tests 2 · ts 1 | `0` | 4 applicable | 3 167 B | byte-identical |
| `fs-c` — Python only, not a git tree | 1 file · py 1 · tests 0 · ts 0 | `0` | 1 applicable · 3 `NO_APLICABLE` | 2 087 B | byte-identical |
| `fs-d` — a git tree with no files | 0 files | `0` | 1 applicable · 3 `NO_APLICABLE` | 2 755 B | byte-identical |

`fs-c` and `fs-d` are the case the whole repository is about: without the gate, both exit `2`
because an instrument that cannot run is a hole. With it, the two refusals are named and the verdict
is `0`.

### What the triage actually saves

Median of five runs, same machine, `--json` only, two separate sessions. Wall clock on a shared
laptop: read the ratio, not the absolute seconds.

| subject | triaged | `--forzar-todos` | saved | instruments skipped |
|---|---|---|---|---|
| `fs-a` (all four applicable) | 1.488 s | 1.643 s | 9.4 % | 0 |
| `fs-c` (one applicable) | 0.875 s | 1.536 s | 43.1 % | 3 |
| `fs-d` (one applicable) | 1.155 s | 1.655 s | 30.2 % | 3 |

The same three subjects measured in an earlier session: `fs-a` 0.799 s vs 0.734 s (**−8.9 %**: the
gate cost 65 ms), `fs-c` 0.195 s vs 0.630 s (69.1 %), `fs-d` 0.466 s vs 0.788 s (40.8 %). `fs-a`
changes sign between the two sessions, and that is the honest reading: where the gate skips nothing,
its cost is noise around zero.

So the ≥ 40 % half of the hypothesis holds where the hypothesis was aimed — repositories without
surface, 30–69 % depending on load — and is falsified as a general claim: the saving equals the cost
of the instruments the gate skips. Three subjects measured before those (a Python tree with tests,
the audit's own checkout, the ratchet's own checkout) saved 0–8 %.

## Tests

Standard library only, 169 tests, four fake instruments written to a temporary
`--raiz` so the subprocess boundary is exercised rather than mocked:

```
/opt/homebrew/bin/python3.14 -m unittest discover -s tests
/opt/homebrew/bin/python3.14 -m frontera_runner --self-test
```

The fakes answer through `<subject>/.fake/<instrument>.json`, because the environment is allowlisted
and the subject is the only channel the runner leaves open on purpose. The suite covers the triage
refusals, the entire exit-code mapping including the `2` trap, a crashing instrument, a timeout, a
missing instrument, seal recomputation and tamper detection, byte identity across two runs,
`NO_MEDIDO` where the instrument omitted its counters, and the 65 536-character cut. On top of
that, the `diff` contract (a receipt tampered with in one byte is `3`, a finding already in base is
not a regression, a deleted measurement is `2` and never "resolved", the guard's per-pair
partition), the two resolution routes, and path invariance: two clones of one subject at two depths,
two different `--raiz`, one seal — with the fixtures' commits pinned to a fixed date, because
otherwise the digest of a fake repository depends on the second it was created in. The package's
own AST is read too: no field may be given a hand-written zero default, and the same reader is a
tool —`python -m frontera_runner.ceros <árbol>`— that any repository can point at its own tree. It
publishes the surface it walked (`archivos`, `podados`, `ilegibles`) in the same object as its
findings, because a `0` without a denominator says *not looked*, not *none*; a file that does not
parse is `HUECO_DE_MEDICION` and a tree with no Python at all is `SIN_SUPERFICIE`, both `2`. The
census is falsified four ways: by a file that writes a zero in front of it, by a legitimate zero
named in the call, by a zero one directory down that a top-level walk would miss, and by two
copies of one tree at two depths having to publish one identical object.

The wheel contract has its own cases: the two artifacts of one release that differ only in their
container are `MISMO_CODIGO`, a byte changed inside a member is `DIVERGE` naming that member and no
other, a member that lives on one side is named with its side, and a side that could not be read —
not a ZIP, no members, a name twice — is a hole that outranks the difference. One case is arity:
one wheel alone answers `20` and not the `2` argparse would have answered on its own.

This file has a reader too. `test_readme_comandos.py` cotes every tag, every wheel and every binary
the README cites against the manifest and against the repository's own tags; forbids any invocation
that resolves through the package index while the index serves something other than the version
whose dated measurement is declared in the README; and checks that the number of tests published in
this section is the number the loader discovers. Its falsifier mutates the text five ways — a bare
index install, an index install with no dated anchor, a stale tag, a wheel that is not the PEP 427
name, an inflated count — and requires five reds. The remote half is opt-in, `FRONTERA_VERIFICAR_EXTERNO=1`,
because a test that reaches the network in every run changes its verdict outside this tree. When it
is on, it does not stop at HTTP 200: it downloads the published wheel, matches its digest against
`SHA256SUMS.txt`, unpacks it into a temporary directory — no `pip`, no environment beyond the URL —
and runs the census from there over a subject with one known zero, requiring the same verdict and
the same bytes the tree's own instrument produces. Then it installs that wheel into an isolated
environment —no index, nothing in `$HOME`— and runs the console script `bin/ceros-implicitos` that
`[project.scripts]` promises under an empty one: what a third party types is the entry point, not a
module behind a `PYTHONPATH`. An artifact that answers 200 and does not run is one more document
that lies.

## Boundaries

- **No imports of instrument internals.** Everything is a subprocess with a declared command. An
  instrument that only works from its own working directory fails here instead of passing quietly.
- **No writes into an instrument's repository.** `PYTHONDONTWRITEBYTECODE=1`, no baseline rewriting,
  nothing but reads.
- **Its own repository.** This runner is not vendored into any instrument. It finds them two ways
  and never mixes them: `--raiz` names sibling checkouts (default: the parent of this repository),
  and with no `--raiz` an absent sibling falls back to the package installed in this interpreter.
  An explicit `--raiz` that is missing an instrument is a hole, not a fallback.
- **Zero third-party dependencies.** Standard library only, Python 3.11 or newer (`tomllib`).

## License

MIT.
