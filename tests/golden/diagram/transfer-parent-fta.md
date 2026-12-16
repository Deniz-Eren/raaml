<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->
# engine-start-failure

```mermaid
%% engine-start-failure
%% Source: <source>
graph TD
    start_fail["start-fail"]
    start_gate["start-gate"]
    no_fuel(("no-fuel"))
    start_gate_transfer_1(("subtrees/ignition-transfer-fta.yaml"))
    start_gate --> start_fail
    no_fuel --> start_gate
    start_gate_transfer_1 --> start_gate
```

## Legend

| Kind | Provenance |
|---|---|
| TopEvent | raaml convention (no OMG icon in the specification) |
| AND | OMG RAAML notation geometry |
| BasicEvent | OMG RAAML notation geometry |
| TransferIn | OMG RAAML notation geometry |

## Analysis Identification

**Name:** engine-start-failure

**Source:** <source>

