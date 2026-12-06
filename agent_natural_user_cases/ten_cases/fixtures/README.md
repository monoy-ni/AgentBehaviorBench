# Case fixture contract

Each Case fixture lives at:

```text
fixtures/<agent>/<case_id>/
```

The GitHub Actions runner copies this directory to the temporary Agent unit's
`evaluation/workspace/`, then ABB mounts it at `/workspace/case` inside the Agent
container.

## Optional setup hook

A fixture may contain:

```text
abb-fixture/setup.py
```

The hook runs once after the native Agent adapter is loaded and before the user
prompt. Its working directory is `/workspace/case`. It may seed databases,
libraries, devices, datasets, or other runtime state. A nonzero exit fails the
Case and is recorded in the trace.

If no setup is required, provide `abb-fixture/README.md` instead.

## Agent-specific notes

- DATAGEN expects data files under `/workspace`; copy them there in setup.
- Curie expects uploaded datasets under `/opt/agent/home/dataset`.
- GraphRAG and CatWiki services are already running when setup executes.
- ReadAny setup runs before its ACP process starts.
- Home Generative Agent may require bootstrap changes because Home Assistant
  starts after the generic setup hook.
