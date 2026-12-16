# FTA YAML Format

## Purpose

Define the FTA YAML format of raaml and its mapping to the OMG RAAML metamodel. The format expresses one Fault Tree Analysis per YAML file and aligns with the FTA metamodel packages of RAAML 1.1 (formal/24-12-01): the FTA Library (`FTALib.xmi`) and the FTA Profile (`FTA.xmi`). The mapping table below is normative. Every YAML field maps to a RAAML metamodel element, and the conformance work recorded in [TASKS.md](../TASKS.md) verifies the alignment against the fetched specification files. The representation decisions are in [ADR-11](../DECISIONS.md).

## Structure

The document has the file model, the document structure, the event definitions, the gate definitions, the transfer nodes, the probability semantics, the well-formedness rules, the mapping table to the OMG metamodel, and a complete example.

## Formatting Rules

- The `kind` values and the enumeration literals are metamodel element names verbatim: `TopEvent` through `ZeroEvent`, `AND` through `NOT`, `OCCURS` and `NOT_OCCUR`. Do not translate, shorten, or lowercase them.
- Every field in this document maps to a metamodel element in the mapping table. A field without a metamodel counterpart is documented as document identification.
- YAML analysis files carry the copyright header required by [CONVENTIONS.md](../CONVENTIONS.md).

---

## File Model

One YAML file is one `FTATree` instance. The tree holds a set of events and gates and their interrelationships, as the `FTATree` class defines: "A collection of FTAElements and their interrelationships for the evaluation of the top event probability." A tree that is developed further as a separate tree references the other file through a transfer node (see [Transfer Nodes](#transfer-nodes)).

Event and gate names are unique within the file. Every reference between elements uses the exact name as the key. Kebab-case names are recommended for events and gates.

## Document Structure

The document has four top-level keys. Unknown keys are not permitted; the format is closed.

| Key | Required | Maps to | Meaning |
|---|---|---|---|
| `format` | yes | document identification, no metamodel counterpart | The format version string, `fta-1.0` for this definition |
| `tree` | yes | `FTATree` class instance | The tree itself: name, description, transfer marker, and top event reference |
| `events` | yes | `Event` subclass instances | Map from event name to event definition; must not be empty |
| `gates` | no | `Gate` subclass instances | Map from gate name to gate definition; optional when the tree has a single event |

The `tree` block has these fields:

| Field | Required | Maps to | Meaning |
|---|---|---|---|
| `name` | yes | `FTATree` instance name (UML `NamedElement`) | The tree name, a non-empty string |
| `description` | no | element documentation (UML `NamedElement`) | Free text describing the tree |
| `transferOut` | no | `TransferOut` stereotype (FTA.xmi) | Boolean, default `false`; `true` marks the tree as a part of another tree through TransferIn |
| `topEvent` | yes | `FTATree.topEvent` property (composite, type `Event`) | The name of the top event in `events` |

## Events

Each entry in `events` is one event instance. The `kind` field names the `Event` subclass from the FTA Library; the FTA Profile stereotype with the same name applies to the corresponding UML class in the OMG tooling representation.

| `kind` value | FTA Library class | Meaning (class documentation) |
|---|---|---|
| `TopEvent` | `TopEvent` | Undesired event, failure, or effect at the top of the fault tree |
| `BasicEvent` | `BasicEvent` | Basic initiating failure requiring no further development |
| `ConditionalEvent` | `ConditionalEvent` | Specific conditions or restrictions that apply to a logic gate |
| `DormantEvent` | `DormantEvent` | Latent failure discovered by periodic tests |
| `HouseEvent` | `HouseEvent` | Event that can be set to occur or not occur |
| `IntermediateEvent` | `IntermediateEvent` | Failure that occurs because of antecedent events acting through gates |
| `UndevelopedEvent` | `UndevelopedEvent` | Event not developed further, for insufficient consequence or missing information |
| `ZeroEvent` | `ZeroEvent` | Event that will never occur |

Event fields:

| Field | Required | Maps to | Meaning |
|---|---|---|---|
| `kind` | yes | the `Event` subclass named by the value | The event kind from the table above |
| `description` | no | element documentation (UML `NamedElement`) | Free text describing the event |
| `probability` | kind-dependent | `FTAElement.probability` (Real, 0 to 1), redefined for `HouseEvent` | See [Probability Semantics](#probability-semantics) |
| `priority` | no | `Event.priority` (Integer, 0 and up) | The order of this event when multiple events are inputs of a SEQ gate; ignored for other gates |

## Gates

Each entry in `gates` is one gate instance. The `kind` field names the `Gate` subclass from the FTA Library. A gate combines the probabilities of its input events to determine the probability of its output event, as the `Gate` class defines.

| `kind` value | FTA Library class | Output event semantics (class documentation) |
|---|---|---|
| `AND` | `AND` | The output occurs if all input events occur |
| `OR` | `OR` | The output occurs if at least one input event occurs |
| `XOR` | `XOR` | The output occurs if exactly one input event occurs |
| `SEQ` | `SEQ` | The output occurs if all input events occur in a specific sequence |
| `INHIBIT` | `INHIBIT` | The output occurs if the single input event occurs in the presence of an enabling condition |
| `MAJORITY_VOTE` | `MAJORITY_VOTE` | The output occurs if at least `m` of the input events occur |
| `NOT` | `NOT` | The output occurs if the input event does not occur |

Gate fields:

| Field | Required | Maps to | Meaning |
|---|---|---|---|
| `kind` | yes | the `Gate` subclass named by the value | The gate kind from the table above |
| `description` | no | element documentation (UML `NamedElement`) | Free text describing the gate |
| `inputs` | yes | `Gate.source` (input association, type `FTAElement`, 0 to many) | Non-empty list; each entry is an event name in `events`, or a transfer node (see [Transfer Nodes](#transfer-nodes)) |
| `output` | yes | `Gate.target` (output association, type `Event`) | The name of the event the gate produces; must be in `events` |
| `condition` | INHIBIT only, optional | `INHIBIT.condition` (condition association, 0 to many) | List of event names; the enabling conditions of the inhibit gate; forbidden on other gate kinds |
| `m` | MAJORITY_VOTE only, required | `MAJORITY_VOTE.m` (Integer) | The number of input events that form the majority; forbidden on other gate kinds |

The metamodel states every edge twice, from both ends: `Event.source` and `Event.target` link an event to a gate, and `Gate.source` and `Gate.target` link a gate to its inputs and output. The format states each edge once, through `inputs` and `output`; the event-side associations are derived from them.

## Transfer Nodes

A fault tree can be developed further in a separate tree. The OMG representation uses two profile stereotypes from `FTA.xmi` for this:

- `TransferOut`: applied to a tree (a `FTATree` specialization). The tree is used as a part of another fault tree, and the computed probability of its top event is used elsewhere.
- `TransferIn`: applied to a property of type `TransferOut` FTA tree. The node indicates that the current tree is developed further as that separate tree.

In the YAML format:

- The referenced tree declares `tree.transferOut: true`.
- The referencing gate lists the other tree in `inputs` as a mapping with a single key `tree`, whose value is a path relative to the referencing file.

The constraint `TypeIsTransferOut` (FTA.xmi) requires that the type of a TransferIn property is a TransferOut FTA tree. The instance validator enforces it: the referenced file must exist and must set `tree.transferOut` to `true`. The probability of a transfer node is the computed top event probability of the referenced tree.

## Probability Semantics

`FTAElement.probability` is a Real value between 0 and 1. The `HouseEvent` class redefines it with the `HouseEventProbability` enumeration (FTALib.xmi), whose literals are `OCCURS` and `NOT_OCCUR`. The per-kind rules:

| Event kind | `probability` rule |
|---|---|
| `TopEvent` | Derived; the result of the fault tree calculation. May be recorded as a number between 0 and 1 after evaluation |
| `BasicEvent` | Input probability; a number between 0 and 1, optional before quantification |
| `ConditionalEvent` | Input probability; a number between 0 and 1, optional |
| `DormantEvent` | Input probability; a number between 0 and 1, optional |
| `HouseEvent` | Required; `OCCURS` or `NOT_OCCUR`. A number is not permitted |
| `IntermediateEvent` | Derived; calculated by the gate from the input probabilities. May be recorded as a number between 0 and 1 after evaluation |
| `UndevelopedEvent` | Optional input probability; a number between 0 and 1 |
| `ZeroEvent` | Always 0. If recorded, the value must be 0 |

The gate probability calculation is defined by the operation bodies in `FTALib.xmi` and the `*ConstraintBlock` classes (`ANDConstraintBlock`, `ORConstraintBlock`, `XORConstraintBlock`, `SEQConstraintBlock`, `INHIBITConstraintBlock`, `MAJORITY_VOTEConstraintBlock`, `NOTConstraintBlock`). The constraint blocks are the internal operational specification of each gate computation; they have no YAML counterpart. The calculations:

| Gate | Output probability from the inputs `p(i)` |
|---|---|
| `AND` | Product of all `p(i)` |
| `OR` | 1 minus the product of all `1 − p(i)` |
| `XOR` | Product form over the exclusive combinations (parity of the inputs) |
| `SEQ` | Product of all `p(i)`; the inputs are ordered by the `priority` field of the events |
| `INHIBIT` | Product of the input probability and all condition probabilities |
| `MAJORITY_VOTE` | Sum over the input combinations where at least `m` inputs occur |
| `NOT` | 1 minus the input probability |

## Well-Formedness Rules

The instance validator (see [TASKS.md](../TASKS.md)) checks these rules on every FTA YAML file:

1. The top-level keys are exactly `format`, `tree`, `events`, and `gates`; `gates` is optional. No other keys are permitted.
2. `tree.name` is a non-empty string; `tree.transferOut` is a boolean; `tree.topEvent` names an event in `events`.
3. `events` is not empty. Every event has a `kind` from the event table. Exactly one event has kind `TopEvent`, and its name equals `tree.topEvent`.
4. For a non-`HouseEvent` event, `probability` is a number between 0 and 1. For a `ZeroEvent`, it is 0 when present. A `HouseEvent` requires `probability` and the value is `OCCURS` or `NOT_OCCUR`; a number is rejected.
5. `priority`, when present, is an integer 0 or greater.
6. `gates` entries each have a `kind` from the gate table. `inputs` is not empty; every input entry names an event in `events` or is a transfer node. `output` names an event in `events`.
7. An event is the `output` of at most one gate; leaf events that no gate produces (basic, house, and zero events) are valid, and the top event is exempt from this rule. The top event is not an input or condition of any gate (ADR-17 records the interpretation of this rule).
8. The event and gate graph is acyclic, within the file and across tree references.
9. An `INHIBIT` gate has exactly one input event. A `MAJORITY_VOTE` gate requires `m` as an integer of 1 or greater. `condition` is permitted only on `INHIBIT`; `m` only on `MAJORITY_VOTE`.
10. A transfer node `tree: <path>` resolves to an existing FTA YAML file whose `tree.transferOut` is `true` (constraint `TypeIsTransferOut`).

## Mapping to the OMG Metamodel

The mapping table lists every YAML field and its metamodel element. The element names are from the fetched `FTALib.xmi` and `FTA.xmi` files; the profile constraints from `FTA.xmi` are satisfied by construction because the `kind` values name the library classes directly.

| YAML field | Metamodel element | File |
|---|---|---|
| `tree` | `FTATree` class; `Tree` profile stereotype with constraint `TreeIsFTATree` | FTALib.xmi, FTA.xmi |
| `tree.name`, `tree.description` | `FTATree` instance name and documentation (UML `NamedElement`) | UML.xmi |
| `tree.transferOut` | `TransferOut` stereotype | FTA.xmi |
| `tree.topEvent` | `FTATree.topEvent` property (composite aggregation, type `Event`) | FTALib.xmi |
| `events.<name>` | `Event` subclass instance; the matching FTA Profile stereotype (for example `BasicEventIsBasicEvent`) | FTALib.xmi, FTA.xmi |
| `events.*.kind` | one of the `Event` subclasses: `TopEvent`, `BasicEvent`, `ConditionalEvent`, `DormantEvent`, `HouseEvent`, `IntermediateEvent`, `UndevelopedEvent`, `ZeroEvent` | FTALib.xmi |
| `events.*.description` | element documentation (UML `NamedElement`) | UML.xmi |
| `events.*.probability` | `FTAElement.probability` (Real, 0 to 1); redefined by `HouseEvent.probability` as `HouseEventProbability` with literals `OCCURS`, `NOT_OCCUR` | FTALib.xmi |
| `events.*.priority` | `Event.priority` (Integer, 0 and up) | FTALib.xmi |
| `gates.<name>.kind` | one of the `Gate` subclasses: `AND`, `OR`, `XOR`, `SEQ`, `INHIBIT`, `MAJORITY_VOTE`, `NOT`; the matching FTA Profile stereotype (for example `ANDIsAND`) | FTALib.xmi, FTA.xmi |
| `gates.*.inputs` | `Gate.source` (input association, type `FTAElement`, 0 to many); an event entry is an `Event` instance, a transfer entry is a `TransferIn`-stereotyped property | FTALib.xmi, FTA.xmi |
| `gates.*.output` | `Gate.target` (output association, type `Event`) | FTALib.xmi |
| `gates.*.condition` | `INHIBIT.condition` (condition association, 0 to many) | FTALib.xmi |
| `gates.*.m` | `MAJORITY_VOTE.m` (Integer) | FTALib.xmi |
| `format` | document identification; no metamodel counterpart | — |

The `Event.source` and `Event.target` associations (input and output, type `Gate`) have no direct YAML field; they are derived from `gates.*.inputs` and `gates.*.output`, which state each edge once.

## Example

A small tree: pump cavitation and filter blockage cause low fuel pressure; low fuel pressure together with a commanded shutdown causes the engine flameout. The standby pump check is a house event set to occur.

```yaml
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
format: fta-1.0
tree:
  name: fuel-supply-failure
  description: Loss of fuel supply to the engine during flight
  transferOut: false
  topEvent: engine-flameout
events:
  engine-flameout:
    kind: TopEvent
    description: The engine stops producing thrust
  low-fuel-pressure:
    kind: IntermediateEvent
    description: The fuel pressure at the engine inlet is too low
  pump-cavitation:
    kind: BasicEvent
    description: The fuel pump ingests vapour and loses prime
    probability: 0.002
  filter-blockage:
    kind: BasicEvent
    description: The fuel filter is blocked by contamination
    probability: 0.005
  standby-pump-off:
    kind: HouseEvent
    description: The operator leaves the standby pump off
    probability: OCCURS
gates:
  pressure-drop:
    kind: OR
    description: Either failure source starves the engine
    inputs: [pump-cavitation, filter-blockage]
    output: low-fuel-pressure
  flameout:
    kind: AND
    description: Low pressure plus the standby pump off starves the engine
    inputs: [low-fuel-pressure, standby-pump-off]
    output: engine-flameout
```

A gate that develops the tree further references another file through a transfer node. The referenced file must set `tree.transferOut` to `true`:

```yaml
gates:
  ignition-failure:
    kind: AND
    inputs:
      - low-fuel-pressure
      - tree: subtrees/ignition-failure.yaml
    output: engine-flameout
```
