<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->
# fuel-pump

The engine fuel pump that delivers fuel at the required pressure

```mermaid
%% fuel-pump
%% Source: <source>
graph LR
    item["fuel-pump"]
    failure_mode{"LossOfFunction"}
    cause_0("The pump seal wears out and leaks")
    effect_0("The engine stops producing thrust; Loss of thrust in flight")
    item --> failure_mode
    cause_0 --> item
    item --> effect_0
```

## Legend

| Kind | Provenance |
|---|---|
| Item | raaml convention (no OMG icon in the specification) |
| FailureMode | raaml convention (no OMG icon in the specification) |
| Cause | raaml convention (no OMG icon in the specification) |
| Effect | raaml convention (no OMG icon in the specification) |

## Analysis Identification

**Name:** fuel-pump

**Description:** The engine fuel pump that delivers fuel at the required pressure

**Source:** <source>

