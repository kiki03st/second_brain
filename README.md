# second_brain

A structure-only model of the human brain: which regions exist, what each belongs to, how they
connect, and which networks group them. Every row names its source. Functions (roles) sit on top of
the structure as separate data and code; the first is the sensory relay.
Python 3.13 standard library only; tests use pytest.

## Commands

```
python -m brain tree [--depth N] [--root ID]   # the hierarchy, root first, children in file order
python -m brain show <region>                  # one region: 상위 chain, 하위 count, 연결, 네트워크, 포트
python -m brain validate                       # counts and OK, or every error and exit 1
python -m brain relay <kind> <content> [--gate REGION=open|closed ...]
                                               # pass an outside input through its thalamic relay
python -m brain --data DIR <command>           # use another data directory
python -m pytest -q
```

`show` takes a region id (`ctx-V1`, `TH`) or a name that matches one region case-insensitively (`V1`,
`thalamus`). An unknown or ambiguous name exits 2 and lists candidates. `show` also lists the roles
assigned to the region under `역할`.

`relay` sends an input of one kind (`human_text`, `attachment`, `tool_result`) in through its port to
the relay nucleus, and from there along a directed connection to the primary sensory area the role
data names. It prints the path, the nucleus's gate, and the arrival (`도착` and `내용`) or the block
(`차단`). Exit 0 when delivered or blocked. When a step is missing from the structure (no port, no
directed connection), it prints `실패` and the reason on stdout and exits 1. `--gate MG=closed`
overrides one nucleus's default gate for this run; a region that is not a relay nucleus, or a value
other than open/closed, exits 2 and lists the choices.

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
  roles/sensory_relay.toml       sensory relay: input kind, relay nucleus, target area, default gate
```

The loader (`brain/load.py`) reads every `*.toml` in `regions/`, `connections/` and `networks/`,
plus `sources.toml`, `interface.toml` and `roles/sensory_relay.toml`, then validates everything in one pass and reports all errors together. Row schemas are the frozen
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

## Adding a role

The sensory relay is the template. A role attaches to the structure in three parts:

1. Assignment is data: `brain/data/roles/<role>.toml`, one row schema in `brain/model.py`, an entry
   in `LAYOUT` in `brain/load.py`, and its checks in the same one-pass validation. The file may be
   absent.
2. Behavior is a pure function in `brain/roles/<role>.py` that takes the Brain, the run-time state
   and the input and returns a result. It only reads the Brain and names no region, port or input
   kind; those come from the role rows. A signal moves from outside to a region only through a port
   row, and from region a to region b only through a directed connection row
   (`brain/pathway.py: directed`). A missing row makes the call fail with the reason; the loader
   does not require it, so a brain with a cut connection still validates.
3. Anything that changes at run time lives outside the structure data, in a state value passed to
   the function. Role data holds only its default (the relay's `gate`).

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
