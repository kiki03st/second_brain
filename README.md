# second_brain

A structure-only model of the human brain: which regions exist, what each belongs to, how they
connect, and which networks group them. It holds no region function. Every row names its source.
Python 3.13 standard library only; tests use pytest.

## Commands

```
python -m brain tree [--depth N] [--root ID]   # the hierarchy, root first, children in file order
python -m brain show <region>                  # one region: 상위 chain, 하위 count, 연결, 네트워크, 포트
python -m brain validate                       # counts and OK, or every error and exit 1
python -m brain --data DIR <command>           # use another data directory
python -m pytest -q
```

`show` takes a region id (`ctx-V1`, `TH`) or a name that matches one region case-insensitively (`V1`,
`thalamus`). An unknown or ambiguous name exits 2 and lists candidates.

## Data layout

```
brain/data/
  sources.toml                   every source; a downloaded file carries its url and sha256
  regions/allen.toml             generated: Allen Human Brain Atlas gray matter (no cortex subtree)
  regions/glasser.toml           generated: 22 Glasser sections and 180 cortical areas (ctx-*) under Cx
  connections/tractography.toml  generated: Rosen & Halgren 2021 diffusion tractography, undirected
  connections/textbook.toml      hand-curated textbook pathways (optional)
  networks/cabnp.toml            generated: 12 CAB-NP networks and their member regions
  interface.toml                 computer mapping (ports); brain data never refers to it
```

The loader (`brain/load.py`) reads every `*.toml` in `regions/`, `connections/` and `networks/`,
then validates everything in one pass and reports all errors together. Row schemas are the frozen
dataclasses in `brain/model.py`. Evidence kinds and whether each may be directed live in
`EVIDENCE_KINDS` there.

## Adding a region

Put hand rows in a new file, for example `brain/data/regions/manual.toml`, and leave the generated
files alone:

```toml
[[region]]
id = "MyNuc"
name = "my nucleus"
parent = "TH"
source = "openstax_ap2e"   # an id from sources.toml; add a [[source]] there if needed
locator = "where in the source"
```

Connections go in a new `connections/*.toml` (`a`, `b`, `directed`, `evidence`, `species`, `source`,
`locator`, optional `weight` and `note`), memberships in a new `networks/*.toml` (`network`, `region`,
`hemisphere` L/R/LR, `parcels`, `source`, `locator`). Run `python -m brain validate`.

## Regenerating

```
python tools/fetch_sources.py          # download raw files into .cache/sources/ and check sha256
python tools/import_allen.py
python tools/import_glasser.py
python tools/import_cabnp.py           # also prints CAB-NP structures with no region ("unmapped")
python tools/import_tractography.py    # also prints the weight distribution behind THRESHOLD
```

Each importer is deterministic: the same raw files give byte-identical output, and a test checks
that the committed files match.
