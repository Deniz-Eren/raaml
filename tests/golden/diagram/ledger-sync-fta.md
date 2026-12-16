<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->
# ledger-sync-data-loss

Loss of the local ledger records in the ledger-sync tool

```mermaid
%% ledger-sync-data-loss
%% Source: <source>
graph TD
    ledger_data_lost["ledger-data-lost"]
    top_gate["top-gate"]
    unrecoverable_loss["unrecoverable-loss"]
    loss_gate["loss-gate"]
    store_damage["store-damage"]
    damage_gate["damage-gate"]
    db_corrupt(("db-corrupt"))
    kill_during_write(("kill-during-write"))
    disk_full(("disk-full"))
    backups_disabled{{"backups-disabled"}}
    sync_abort["sync-abort"]
    abort_gate["abort-gate"]
    token_expired(("token-expired"))
    remote_unreachable(("remote-unreachable"))
    top_gate --> ledger_data_lost
    unrecoverable_loss --> top_gate
    loss_gate --> unrecoverable_loss
    store_damage --> loss_gate
    damage_gate --> store_damage
    db_corrupt --> damage_gate
    kill_during_write --> damage_gate
    disk_full --> damage_gate
    backups_disabled -. condition .-> loss_gate
    sync_abort --> top_gate
    abort_gate --> sync_abort
    token_expired --> abort_gate
    remote_unreachable --> abort_gate
```

## Legend

| Kind | Provenance |
|---|---|
| TopEvent | raaml convention (no OMG icon in the specification) |
| OR | OMG RAAML notation geometry |
| IntermediateEvent | raaml convention (no OMG icon in the specification) |
| INHIBIT | OMG RAAML notation geometry |
| BasicEvent | OMG RAAML notation geometry |
| HouseEvent | OMG RAAML notation geometry |

## Analysis Identification

**Name:** ledger-sync-data-loss

**Description:** Loss of the local ledger records in the ledger-sync tool

**Source:** <source>

