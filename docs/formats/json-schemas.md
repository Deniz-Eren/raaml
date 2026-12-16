# JSON Schema Documents

## Purpose

Define the JSON Schema documents that enforce the raaml YAML analysis formats: the FTA format schema for `fta-1.0`, the FMEA format schema for `fmea-1.0`, and the common meta-schema for the shared RAAML concepts. The schemas are the machine-readable enforcement of the normative format definitions [fta-yaml.md](fta-yaml.md), [fmea-yaml.md](fmea-yaml.md), and [shared-yaml.md](shared-yaml.md); they add no fields of their own. Every schema field corresponds to a field of a format definition, and every field maps to a OMG RAAML metamodel element through the mapping table of its format document. The representation decisions are in [ADR-14](../DECISIONS.md).

## Structure

The document has the schema files, the common meta-schema, the FTA schema, the FMEA schema, the division between the schemas and the instance validator, the metamodel alignment, the validation procedure, and an example.

## Formatting Rules

- The schemas obey the JSON Schema draft 2020-12 vocabulary. The `$schema` keyword of every file names the draft.
- The formats are closed: every object level of every schema sets `additionalProperties: false`. A field that the format documents do not define is rejected by the schema.
- The `kind` values and the enumeration literals of the schemas are the metamodel element names verbatim, as the format documents require.
- The schemas live in `src/raaml/schemas/` and ship with the package through the `package-data` entry in `pyproject.toml`.

---

## Schema Files

| File | `$id` | Validates |
|---|---|---|
| [raaml-common-1.0.schema.json](../../src/raaml/schemas/raaml-common-1.0.schema.json) | `raaml-common-1.0.schema.json` | The shared RAAML concepts: the `$defs` the two format schemas reference, and a standalone `situations` document |
| [fta-1.0.schema.json](../../src/raaml/schemas/fta-1.0.schema.json) | `fta-1.0.schema.json` | One FTA YAML analysis file |
| [fmea-1.0.schema.json](../../src/raaml/schemas/fmea-1.0.schema.json) | `fmea-1.0.schema.json` | One FMEA YAML analysis file |

All three files sit in the same directory and reference each other by the relative `$id` URI, so a validator that loads them from that directory resolves every reference without a base URI configuration. The two format schemas reference the common meta-schema for the shared building blocks (`nonEmptyString`, `description`, `id`) and inherit the shared situation vocabulary from it.

## The Common Meta-Schema

The common meta-schema implements the shared vocabulary of [shared-yaml.md](shared-yaml.md) as defined in [ADR-13](../DECISIONS.md). Its `$defs` block carries:

| `$def` | Content | Metamodel source |
|---|---|---|
| `nonEmptyString` | A string of at least one character | — (structural) |
| `description` | Free-text element documentation | UML `NamedElement` documentation |
| `id` | A human readable identifier string | `IDCarrier` stereotype, `Id` extension property (CoreRAAML.xmi) |
| `situationKind` | The seven verbatim situation kind values: `FailureMode`, `Fault`, `Error`, `Hazard`, `UndesiredState`, `Scenario`, `Loss` | GeneralRAAML.xmi stereotypes and GeneralRAAMLLib.xmi classes |
| `controllingMeasureKind` | The four verbatim measure kind values: `Prevention`, `Mitigation`, `Detection`, `Recommendation` | GeneralRAAML.xmi `ControllingMeasure` sub-stereotypes |
| `situation` | One situation block: `kind` (required), `description`, `id`, `causes`, `relevantTo`, `violates`, `controllingMeasures` | `AnySituation` (CoreRAAMLLib.xmi), `Causality`, `RelevantTo`, `Violates`, `ControllingMeasure` (CoreRAAML.xmi) |
| `controllingMeasure` | One measure block: `kind` (required), `description`, `affects` | `ControllingMeasure` stereotype and its `affects` extension property |
| `situations` | A non-empty map from situation name to situation block | — (structural) |

The root of the common schema is a closed object with one optional key, `situations`, so the schema also validates a standalone shared situation document of the shape the shared-yaml.md example shows. The closed `fta-1.0` and `fmea-1.0` formats do not gain a `situations` key; the vocabulary serves the meta-schema and future analysis formats (ADR-13).

## The FTA Schema

The FTA schema enforces the closed document structure of [fta-yaml.md](fta-yaml.md):

- The top-level keys are exactly `format`, `tree`, and `events`, with `gates` optional; `additionalProperties: false` rejects any other key. `format` is the constant `fta-1.0`.
- The `tree` block requires `name` and `topEvent`; `transferOut` is a boolean with the default `false`.
- `events` is a non-empty map. Each event requires `kind` from the eight `Event` subclass values verbatim. The `probability` field accepts a number between 0 and 1 (the `FTAElement.probability` Real) or the two `HouseEventProbability` literals `OCCURS` and `NOT_OCCUR`. Two conditional rules add the per-kind semantics: a `HouseEvent` requires `probability` and the value must be an enumeration literal, and a `ZeroEvent` probability, when present, must be the constant `0`. `priority` is an integer of 0 and up (`Event.priority`).
- `gates` entries require `kind`, `inputs`, and `output`. `inputs` is a non-empty list whose entries are event names or transfer node objects with a single `tree` key (the `TransferIn` node). The conditional rules add the gate-kind semantics: `condition` is permitted only on `INHIBIT`, an `INHIBIT` gate has at most one input, `m` is required on `MAJORITY_VOTE` and forbidden on the other kinds, and `m` is an integer of 1 and up.

## The FMEA Schema

The FMEA schema enforces the closed document structure of [fmea-yaml.md](fmea-yaml.md):

- The top-level keys are exactly `format`, `item`, `failureMode`, `causes`, `effects`, and `rpn`, with `causes`, `effects`, and `rpn` optional; `additionalProperties: false` rejects any other key. `format` is the constant `fmea-1.0`.
- The `item` block requires `name`; `description` and `id` are optional (`id` maps to the `IDCarrier` `Id` extension property).
- `failureMode` is required and its `kind` is one of the seven function failure class values verbatim (`LossOfFunction` through `UnintendedFunction`). `detectability` is a number; `premitigationDetectabilities` is a list of numbers.
- `causes` and `effects`, when present, are non-empty maps. A cause entry has the optional fields `description`, `occurrence` (number), and `premitigationOccurrences` (list of numbers); an effect entry has `description`, `severity` (number), and `premitigationSeverities` (list of numbers).
- The `rpn` block has the optional fields `RPN` (number) and `previousRPNValues` (list of numbers).

## The Schemas and the Instance Validator

JSON Schema states the shape of a document; it cannot state rules that reach across the document or across files. The division between the schemas and the instance validator (`src/raaml/validator.py`, ADR-17) is exact. The tables list the well-formedness rules of the format documents and where each rule is enforced.

FTA rules from [fta-yaml.md](fta-yaml.md#well-formedness-rules):

| Rule | Enforced by |
|---|---|
| 1. Closed top-level keys; `gates` optional | Schema |
| 2. `tree.name` non-empty; `transferOut` boolean; `topEvent` names an event | Schema (first two); validator (name resolution) |
| 3. `events` not empty; every event has a `kind` from the table; exactly one `TopEvent` and its name equals `tree.topEvent` | Schema (first two); validator (single top event, name match) |
| 4. Probability rules per kind, including the `HouseEvent` enumeration and the `ZeroEvent` zero | Schema |
| 5. `priority` is an integer 0 or greater | Schema |
| 6. Gate `kind` from the table; `inputs` non-empty with event names or transfer nodes; `output` names an event | Schema (shape); validator (name resolution) |
| 7. An event is the output of at most one gate (the top event is exempt); the top event is not an input or condition of any gate | Validator |
| 8. The event and gate graph is acyclic, within the file and across tree references | Validator |
| 9. `INHIBIT` has exactly one input event; `MAJORITY_VOTE` requires `m`; `condition` and `m` are kind-restricted | Schema (count and kind restrictions); validator (the input is an event, not a transfer node) |
| 10. A transfer node resolves to an existing FTA file whose `tree.transferOut` is `true` (`TypeIsTransferOut`) | Validator |

FMEA rules from [fmea-yaml.md](fmea-yaml.md#well-formedness-rules):

| Rule | Enforced by |
|---|---|
| 1. Closed top-level keys; `format`, `item`, `failureMode` required | Schema |
| 2. `item.name` non-empty; `item.id` a string | Schema |
| 3. `failureMode.kind` from the seven class names; `failureMode` present | Schema |
| 4. `causes` and `effects` non-empty when present; keys unique | Schema (non-empty); the YAML map structure gives uniqueness |
| 5. Ratings are numbers; `premitigation*` fields and `previousRPNValues` are lists of numbers | Schema |
| 6. The recorded `rpn.RPN` equals `severity × detectability × occurrence` where the item has one cause, one rating each | Validator (floating-point arithmetic) |
| 7. No unknown keys at any level | Schema |

Shared rules from [shared-yaml.md](shared-yaml.md#well-formedness-rules):

| Rule | Enforced by |
|---|---|
| 1. `situations` is a non-empty map of unique names | Schema (non-empty); the YAML map structure gives uniqueness |
| 2. Every situation `kind` from the kind table, verbatim | Schema |
| 3. `id`, when present, is a string | Schema |
| 4. Every `causes` entry names a situation in the same map; the causal graph is acyclic | Validator |
| 5. `relevantTo` and `violates` entries are non-empty strings | Schema |
| 6. `controllingMeasures` is a map of measures; every measure `kind` from the measure table; `affects` entries non-empty | Schema |
| 7. A situation, a measure, and a causal edge are stated once | Schema (the closed blocks place every field at its owner) |

## Metamodel Alignment

The schemas add no metamodel semantics of their own; the alignment proof stays in the format documents. Every schema field is a format-document field, and every format-document field maps to a metamodel element in the mapping table of its document: [fta-yaml.md](fta-yaml.md#mapping-to-the-omg-metamodel), [fmea-yaml.md](fmea-yaml.md#mapping-to-the-omg-metamodel), and [shared-yaml.md](shared-yaml.md#mapping-to-the-omg-metamodel). The conformance checker (`src/raaml/conformance.py`, ADR-16) reads the schemas together with `src/raaml/conformance-mapping.yaml`, the machine-readable projection of those mapping tables, and proves against the metamodel index that every schema field has a mapping entry, every target resolves to a metamodel element, and every in-scope metamodel element is either mapped or recorded in the mapping document as without a YAML field.

The `description` fields inside the schema files quote the metamodel documentation of the element each field maps to, so the alignment is visible at the field level in the schema as well.

## Validation Procedure

A YAML analysis file is validated by loading the YAML document, converting it to the JSON data model, and checking it against the format schema with a draft 2020-12 validator. The `jsonschema` Python library resolves the relative `$id` references when all three schema files are registered from the same directory; the instance validator adds the `jsonschema` library and its `referencing` registry as pinned project dependencies, recorded in [THIRD-PARTY-NOTICES.md](../THIRD-PARTY-NOTICES.md). The CLI validation command (`raaml validate`, ADR-17 and ADR-19) wraps this procedure and reports the schema errors with their dotted locations.

## Example

A valid FTA document is the example of [fta-yaml.md](fta-yaml.md#example); a valid FMEA document is the example of [fmea-yaml.md](fmea-yaml.md#example); a valid standalone situation document is the example of [shared-yaml.md](shared-yaml.md#example). The schema examples below show the rejection side.

A `HouseEvent` with a numeric probability is rejected, because the `HouseEvent` rule of the FTA schema requires the `HouseEventProbability` enumeration:

```yaml
events:
  standby-pump-off:
    kind: HouseEvent
    probability: 1.0   # rejected: a HouseEvent probability is OCCURS or NOT_OCCUR
```

A `MAJORITY_VOTE` gate without the `m` field is rejected, because the gate-kind rule of the FTA schema requires it:

```yaml
gates:
  vote:
    kind: MAJORITY_VOTE   # rejected: a MAJORITY_VOTE gate requires m
    inputs: [pump-cavitation, filter-blockage, relay-failure]
    output: low-fuel-pressure
```

An FMEA document with a `hazards` key is rejected, because the FMEA format is closed and the FMEA Library redefines the hazard element with multiplicity zero (ADR-12):

```yaml
format: fmea-1.0
item:
  name: fuel-pump
failureMode:
  kind: LossOfFunction
hazards: []   # rejected: the format is closed; the hazard has no FMEA counterpart
```
