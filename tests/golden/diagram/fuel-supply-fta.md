<!-- Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com> -->
# fuel-supply-failure

Loss of fuel supply to the engine during flight

```mermaid
%% fuel-supply-failure
%% Source: <source>
graph TD
    engine_flameout[engine-flameout]
    flameout[flameout]
    low_fuel_pressure[low-fuel-pressure]
    standby_pump_off{{standby-pump-off}}
    pressure_drop[pressure-drop]
    pump_cavitation((pump-cavitation))
    filter_blockage((filter-blockage))
    pressure_drop --> low_fuel_pressure
    pump_cavitation --> pressure_drop
    filter_blockage --> pressure_drop
    flameout --> engine_flameout
    low_fuel_pressure --> flameout
    standby_pump_off --> flameout
```

## Legend

| Kind | Provenance |
|---|---|
| TopEvent | raaml convention (no OMG icon in the specification) |
| AND | OMG RAAML notation geometry |
| IntermediateEvent | raaml convention (no OMG icon in the specification) |
| HouseEvent | OMG RAAML notation geometry |
| OR | OMG RAAML notation geometry |
| BasicEvent | OMG RAAML notation geometry |

## Analysis Identification

**Name:** fuel-supply-failure

**Description:** Loss of fuel supply to the engine during flight

**Source:** <source>

