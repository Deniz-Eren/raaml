<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->
# http-client

The HTTP client of ledger-sync that calls the remote accounting API

```mermaid
%% http-client
%% Source: <source>
graph LR
    item["http-client"]
    failure_mode{"LossOfFunction"}
    cause_0("The token-manager does not refresh the expired access token before the request")
    effect_0("Every API request in the sync run fails and the run aborts before the merge commits")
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

**Name:** http-client

**Description:** The HTTP client of ledger-sync that calls the remote accounting API

**Source:** <source>

