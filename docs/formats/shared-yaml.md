# Shared RAAML YAML Mapping

## Purpose

Define the shared YAML mapping for the Core RAAML and General RAAML elements that both analyses build on. The mapping covers the Core Profile elements `Situation`, `IDCarrier`, `RelevantTo`, `Violates`, and `ControllingMeasure` (`CoreRAAML.xmi`), and the General Concepts Profile elements `Item`, `FailureMode`, `Fault`, `Error`, `Hazard`, `Prevention`, `Detection`, and `Mitigation` (`GeneralRAAML.xmi`), with the library classes they mark: `AnySituation`, `Scenario`, `UndesiredState`, `Loss`, `Hazard`, and `FailureMode` (`CoreRAAMLLib.xmi`, `GeneralRAAMLLib.xmi`). The FTA format ([fta-yaml.md](fta-yaml.md)) and the FMEA format ([fmea-yaml.md](fmea-yaml.md)) are closed documents and do not change; this document defines the common vocabulary that the shared meta-schema implements, and it records where each shared element is consumed by the two formats today. The mapping table below is normative. The representation decisions are in [ADR-13](../DECISIONS.md).

## Structure

The document has the concept hierarchy, the shared YAML vocabulary (the situation block, the identification field, the causal edges, the relevance and violation links, the controlling measures, and the item boundary), the consumption of the vocabulary by the two analysis formats, the metamodel elements without a YAML field, the well-formedness rules, the mapping table to the OMG metamodel, and an example.

## Formatting Rules

- The `kind` values of situations and of controlling measures are metamodel element names verbatim. Do not translate, shorten, or lowercase them.
- Every field in this document maps to a metamodel element in the mapping table. A field without a metamodel counterpart is documented as document identification.
- This document defines vocabulary, not a file format. The closed formats `fta-1.0` and `fmea-1.0` do not gain keys from it; the JSON Schema task in [TASKS.md](../TASKS.md) implements it as the common meta-schema for the shared RAAML concepts.

---

## Concept Hierarchy

Both analyses sit on the same root. The `AnySituation` class (`CoreRAAMLLib.xmi`) is "the universal root of all situations"; a situation occurrence is "a system being in a given place at given time and in a given state." The inheritance chains show the grounding:

| Analysis element | Inheritance chain |
|---|---|
| FTA event | `Event` → `FTAElement` → `DysfunctionalEvent` → `AbstractEvent` → `AnySituation` |
| FTA tree | `FTATree` → `Scenario` and `FTATree` → `FTAElement` |
| FMEA item | `FMEAItem` → `AbstractFMEAItem` → `AbstractRisk` → `Scenario` → `AnySituation` |
| FMEA failure mode | the seven function failure classes → `FailureMode` → `AbstractFailureMode` → `UndesiredState` → `DysfunctionalEvent` → `AbstractEvent` → `AnySituation` |
| FMEA effect | `Effect` or `Loss` → `AbstractEffect` → `DysfunctionalEvent` → `AbstractEvent` → `AnySituation` |

The situation stereotype of the Core Profile (`CoreRAAML.xmi`) marks a situation in the OMG tooling representation: "A situation is a SysML v1.6 Block... The situation stereotype is only needed to distinguish situations from other types of blocks." The YAML formats express the library semantics directly; the stereotype is the tooling marker that the consumption table references.

## Shared YAML Vocabulary

### The Situation Block

The shared situation block expresses one situation instance. It is the vocabulary entry for any situation that a method format does not give a dedicated block to; the FTA and FMEA formats express their own situations through their dedicated blocks (see [Consumption](#consumption-by-the-two-analysis-formats)).

```yaml
situations:
  <name>:
    kind: <kind value from the table below>
    description: <free text>
    id: <identification string>
    causes: [<situation names>]
    relevantTo: [<element references>]
    violates: [<prescription references>]
    controllingMeasures:
      <name>:
        kind: <Prevention | Mitigation | Detection | Recommendation>
        description: <free text>
        affects: [<attribute names>]
```

The `kind` field names a General Concepts Profile stereotype or a General Concepts Library class, verbatim. Two elements exist in both forms, the stereotype that marks the situation in tooling and the library class that defines its semantics; the table gives both:

| `kind` value | GeneralRAAML stereotype | Library class | Meaning (metamodel documentation) |
|---|---|---|---|
| `FailureMode` | `FailureMode` | `FailureMode` | The manner in which a system or part can fail (ISO 26262-1:2018, 3.51, modified); "A failure is an instance of a FailureMode" |
| `Fault` | `Fault` | — | "Abnormal condition that may cause a reduction in, or loss of, the capability of a functional unit to perform a required function" (IEC 61508-4, 3.6.1) |
| `Error` | `Error` | — | "The discrepancy between a computed, observed or measured value or condition and the true, specified or theoretically correct value or condition" (IEC 61508-4, 3.6.11) |
| `Hazard` | `Hazard` | `Hazard` | "A potential source of harm" (IEC 61508-4, 3.1.2); the source of harm is non-malicious; the library class specializes `HarmPotential` |
| `UndesiredState` | — | `UndesiredState` | "An element's condition as a specific time which represents an unintended situation" |
| `Scenario` | — | `Scenario` | "A composite situation, consisting of multiple steps (that are themselves situations)"; the steps have causal ordering |
| `Loss` | — | `Loss` | "any effect that is unacceptable and should be prevented" (STPA); for example loss of human life, damage, or mission loss |

`Fault` and `Error` exist only as stereotypes in `GeneralRAAML.xmi`; they mark situations whose library semantics come from the causal associations `Activation`, `ErrorPropagation`, and `ErrorRealization` (see [Causal Edges](#causal-edges)).

Situation fields:

| Field | Required | Maps to | Meaning |
|---|---|---|---|
| `kind` | yes | the stereotype or library class named by the value | The situation kind from the table above |
| `description` | no | element documentation (UML `NamedElement`) | Free text describing the situation |
| `id` | no | `IDCarrier` stereotype, `Id` extension property (String) (`CoreRAAML.xmi`) | A human-readable identifier; see [Identification](#identification-idcarrier) |
| `causes` | no | `AnySituation.from` (`Causality` association, `CoreRAAMLLib.xmi`) | List of situation names this situation causes; see [Causal Edges](#causal-edges) |
| `relevantTo` | no | `RelevantTo` stereotype (`CoreRAAML.xmi`) | List of system model element references that give context; see [Relevance and Violation](#relevance-and-violation) |
| `violates` | no | `Violates` stereotype (`CoreRAAML.xmi`) | List of prescription references the situation violates; see [Relevance and Violation](#relevance-and-violation) |
| `controllingMeasures` | no | `ControllingMeasure` stereotype (`CoreRAAML.xmi`) | Map from measure name to measure definition; see [Controlling Measures](#controlling-measures) |

### Identification (IDCarrier)

The `IDCarrier` stereotype (`CoreRAAML.xmi`) is an "Additional stereotype for carrying human-readable identification data"; its `Id` extension property is a String, "Human readable identifier." In YAML the identification is the optional `id` field of any situation, and the `id` field of the FMEA `item` block ([fmea-yaml.md](fmea-yaml.md)), which consumes the same mapping. The value is a string chosen by the analyst, for example a part number or a requirement identifier.

### Causal Edges

The `AnySituation` class states the `Causality` association from both ends: `from` is "A situation which precedes the one at the other end of the Causality relationship," and `to` is "A situation which follows." The shared vocabulary states each edge once, through the `causes` field of the preceding situation: an entry `x` in `S.causes` states that `S` is the `from` end and `x` is the `to` end, that is, `S` causes `x`. This is the same single-statement principle the FTA format uses for the gate edges (ADR-11).

The General Concepts Library specializes `Causality` with three associations, all of which inherit from it:

- `Activation`: "the propagation of the initial AbstractCause situation to the DysfunctionalEvent situation in the system" (a `Fault` situation activates an `Error` situation).
- `ErrorPropagation`: "the propagation of errors (one error leading to another) throughout the system."
- `ErrorRealization`: "the propagation of an error to a failure."

The generic `causes` edge covers these specialized associations, because every situation relationship inherits from `Causality`; the format does not restate the specialization. The instance validator resolves each `causes` entry to a situation name in the same block.

### Relevance and Violation

The `RelevantTo` stereotype (`CoreRAAML.xmi`) links a situation "to system model elements to provide context and relevance for the Situation"; for example, a situation "where the insulin pump cannot be charged would be related to the main battery element in the system model." The `Violates` stereotype indicates "a situation where a system is violating a prescription (requirement, constraint, etc.)."

In YAML both are lists of references on the situation block:

- `relevantTo`: entries name system model elements, for example a part name, a requirement identifier, or a model path. The entries are strings; the elements themselves live in the system model that the analysis references, not in the YAML file.
- `violates`: entries name prescriptions, for example requirement identifiers or design constraints.

Both stereotypes extend UML `Dependency` and carry the constraint `ClientIsSituation` (`CoreRAAML.xmi`): the client of the dependency must be a Situation. The YAML placement satisfies the constraint by construction: the lists live inside a situation block, so the client is always the owning situation. The General Concepts Profile specializes `RelevantTo` with the `PresentIn` stereotype, which "Declares that a specific situation (e.g. weakness, vulnerability) is persistent when the part/block is included in the system"; the format records `PresentIn` through a `relevantTo` entry whose text names the persistence, and the conformance checker accounts for the stereotype (see [Elements Without a YAML Field](#metamodel-elements-without-a-yaml-field)).

### Controlling Measures

The `ControllingMeasure` stereotype (`CoreRAAML.xmi`, abstract) is "A measure taken to address (mitigate severity, reduce probability of occurrence, increase probability of detection) a potential or real adverse situation." It extends UML `Dependency` and carries the `affects` extension property (0 to many, type `Property`): "Indicates that this controlling measure influences (typically improves) a particular quantitative attribute of the situation." The constraint `SupplierIsSituation` requires that the supplier of the dependency is a Situation.

The General Concepts Profile defines the measure kinds as stereotypes that generalize `ControllingMeasure`:

| `kind` value | Stereotype | Meaning (stereotype documentation) |
|---|---|---|
| `Prevention` | `Prevention` | "A kind of ControllingMeasure taken to reduce probability of occurrence of the situation under analysis" |
| `Mitigation` | `Mitigation` | "A kind of ControllingMeasure taken to reduce severity of the situation under analysis" |
| `Detection` | `Detection` | "A kind of ControllingMeasure taken to increase probability of detecting the situation under analysis" |
| `Recommendation` | `Recommendation` | "used to connect the situation to an action item"; documented for completeness, since the profile defines it |

Measure fields:

| Field | Required | Maps to | Meaning |
|---|---|---|---|
| `kind` | yes | one of the four `ControllingMeasure` stereotypes above | The measure kind from the table |
| `description` | no | element documentation (UML `NamedElement`) | Free text describing the measure |
| `affects` | no | `ControllingMeasure.affects` (0 to many, type `Property`) | List of quantitative attribute names the measure influences, for example `occurrence`, `detectability`, `severity`, or `probability` |

The client of a controlling measure is the owning situation, which satisfies `SupplierIsSituation` by construction in the same way as for `RelevantTo` and `Violates`: the measure entries live inside a situation block.

### The Item Boundary

The `Item` stereotype (`GeneralRAAML.xmi`, abstract) "defines a notional boundary for a risk analysis." It carries the extension properties `member` (elements inside the boundary) and `boundaryMember` (elements on the boundary, which "act as interaction points between inside and outside of the item"). The profile defines two concrete kinds: `SingleElementItem`, "an item that is defined by an individual block" (with the `referencedElement` property), and `ElementGroupBasedItem`, "an item that is defined by a set of elements using the SysML element group mechanism."

The FMEA format consumes the `Item` stereotype through its `item` block: the `FMEAItem` instance is, in the OMG tooling representation, an `Item`-stereotyped block ([fmea-yaml.md](fmea-yaml.md), mapping table). The `member` and `boundaryMember` properties have no field in the closed formats; they are recorded for the conformance checker and available to a future analysis format built on this vocabulary (see [Elements Without a YAML Field](#metamodel-elements-without-a-yaml-field)).

## Consumption by the Two Analysis Formats

The closed formats consume the shared vocabulary through their dedicated blocks. The table records the consumption; a shared element with no consumption is available to the meta-schema and to future formats.

| Shared element | FTA format (`fta-1.0`) | FMEA format (`fmea-1.0`) |
|---|---|---|
| `Situation` / `AnySituation` | Every event is a situation: the `Event` chain ends at `AnySituation`; the event `kind` values name the `FTAElement` subclasses | Every item is a situation: the `AbstractFMEAItem` chain ends at `AnySituation` through `AbstractRisk` and `Scenario` |
| `Scenario` | The tree is a scenario: `FTATree` generalizes `Scenario`; the event/gate graph orders the steps | The item is a scenario: `AbstractRisk` generalizes `Scenario`; the FMEA Library fixes the scenario shape to failure mode, causes, and effects (ADR-12) |
| `IDCarrier` | No field; the closed format does not carry an `id` on events | `item.id` maps to the `Id` extension property |
| `FailureMode` | Not consumed | The `failureMode` block is the `FailureMode` situation; the `kind` values are the seven function failure subclasses of the library class |
| `Fault`, `Error`, `Hazard`, `UndesiredState`, `Loss` | Not consumed | `Loss` is recorded as an effect whose description names the loss (ADR-12); the FMEA Library redefines `harmPotential` with multiplicity [0], so no hazard field exists (ADR-12) |
| `RelevantTo`, `Violates`, `ControllingMeasure` and the measure kinds | Not consumed; available to the shared meta-schema and to future formats | Not consumed; available to the shared meta-schema and to future formats |
| `Item` | Not consumed | The `item` block is the `Item`-stereotyped `FMEAItem` block |

## Metamodel Elements Without a YAML Field

The elements below have no field in the shared vocabulary or in the closed formats. They are recorded here so the conformance checker can account for them:

- `PresentIn` (`GeneralRAAML.xmi`): a `RelevantTo` subtype with no separate YAML field; see [Relevance and Violation](#relevance-and-violation).
- `Activation`, `ErrorPropagation`, `ErrorRealization` (`GeneralRAAMLLib.xmi`): the causal associations inherit from `Causality`; the generic `causes` edge covers them.
- `Item.member`, `Item.boundaryMember`, `SingleElementItem.referencedElement` (`GeneralRAAML.xmi`): the item boundary detail has no field in the closed formats.
- `ElementGroupBasedItem` (`GeneralRAAML.xmi`): the SysML element group mechanism has no YAML counterpart.
- `FailureState` (`GeneralRAAML.xmi`): a stereotype on UML `State`, "tied to FailureModes via the RelevantTo dependency"; the state machine notation is outside the YAML scope.
- `Undeveloped` (`GeneralRAAML.xmi`): a marker stereotype for incomplete concepts; the FTA format expresses undeveloped events through the `UndevelopedEvent` kind, so no separate field is needed.
- `AbstractEvent.likelihood`, `AbstractCause.occurrence`, `AbstractEffect.severity`, `AbstractFailureMode.detectability`, `AbstractRisk.score`, `.trigger`, `.harm`, `.harmPotential` (`GeneralRAAMLLib.xmi`): the untyped placeholder attributes. The method formats carry the typed redefinitions: `Cause.occurrence` (Real), `Effect.severity` (Real), `FailureMode.detectability` (Real), and `FMEAItem.RPN`. The `AbstractRisk` trigger and harm structure has no FMEA counterpart; the FMEA Library fixes the scenario shape through the composite associations (ADR-12).
- `Factor`, `Limitation` (`GeneralRAAMLLib.xmi`): situation classes for contributing conditions ("A situation that contributes to a result or outcome"; "A limiting condition; restrictive weakness; lack of capacity"). They are situation kinds the vocabulary does not list as `kind` values in this version; a future format version may add them.
- `Scenario.scenarioStep` (`GeneralRAAMLLib.xmi`): the scenario step composition; the FTA format orders the steps through the gate graph, and the FMEA format fixes the shape (ADR-12).

## Well-Formedness Rules

The instance validator and the shared meta-schema enforce these rules on every shared situation block:

1. `situations` is a map from unique names to situation definitions; it is not empty when present.
2. Every situation has a `kind` from the kind table. The seven `kind` values are verbatim metamodel element names.
3. `id`, when present, is a string.
4. Every `causes` entry names a situation in the same `situations` map. The causal graph is acyclic.
5. Every `relevantTo` and `violates` entry is a non-empty string naming an external element or prescription.
6. `controllingMeasures` is a map from unique names to measure definitions. Every measure has a `kind` from the measure table. Every `affects` entry is a non-empty string.
7. A situation, a measure, and a causal edge are stated once, at the situation that owns them. The `to` ends of the `Causality` association and the supplier ends of the profile dependencies are derived from the owning block.

## Mapping to the OMG Metamodel

The mapping table lists every shared YAML field and its metamodel element. The element names are from the fetched `CoreRAAMLLib.xmi`, `CoreRAAML.xmi`, `GeneralRAAMLLib.xmi`, and `GeneralRAAML.xmi` files.

| YAML field | Metamodel element | File |
|---|---|---|
| `situations.<name>` | `AnySituation` subclass instance, marked by the `Situation` stereotype in tooling | CoreRAAMLLib.xmi, CoreRAAML.xmi |
| `situations.*.kind` | the named stereotype: `FailureMode`, `Fault`, `Error`, `Hazard` (GeneralRAAML.xmi, each generalizes `Situation`); or the named library class: `UndesiredState`, `Scenario`, `Loss` (GeneralRAAMLLib.xmi) | GeneralRAAML.xmi, GeneralRAAMLLib.xmi |
| `situations.*.description` | element documentation (UML `NamedElement`) | UML.xmi |
| `situations.*.id` | `IDCarrier` stereotype, `Id` extension property (String) | CoreRAAML.xmi |
| `situations.*.causes` | `AnySituation.from` (the `Causality` association, 0 to many, both ends type `AnySituation`); the entry is the `to` end | CoreRAAMLLib.xmi |
| `situations.*.relevantTo` | `RelevantTo` stereotype (extends UML `Dependency`; constraint `ClientIsSituation`); a `PresentIn` application is recorded through an entry | CoreRAAML.xmi, GeneralRAAML.xmi |
| `situations.*.violates` | `Violates` stereotype (extends UML `Dependency`; constraint `ClientIsSituation`) | CoreRAAML.xmi |
| `situations.*.controllingMeasures.<name>` | `ControllingMeasure` stereotype instance (abstract; extends UML `Dependency`; constraint `SupplierIsSituation`); the `kind` values name the generalizing stereotypes `Prevention`, `Mitigation`, `Detection`, `Recommendation` | CoreRAAML.xmi, GeneralRAAML.xmi |
| `situations.*.controllingMeasures.*.kind` | one of the four `ControllingMeasure` sub-stereotypes above | GeneralRAAML.xmi |
| `situations.*.controllingMeasures.*.description` | element documentation (UML `NamedElement`) | UML.xmi |
| `situations.*.controllingMeasures.*.affects` | `ControllingMeasure.affects` (extension property, 0 to many, type `Property`) | CoreRAAML.xmi |
| `item` (FMEA) | `FMEAItem` instance; in tooling an `Item`-stereotyped block (`SingleElementItem` or `ElementGroupBasedItem` kind) | FMEALib.xmi, GeneralRAAML.xmi |
| `item.id` (FMEA) | `IDCarrier` stereotype, `Id` extension property | CoreRAAML.xmi |

## Example

A shared situation block: a fault activates an error that leads to a hazard; the hazard violates a safety requirement and is related to the pump element; prevention, mitigation, and detection measures address it. The surrounding file depends on the analysis that consumes the block; the FTA and FMEA formats do not add a `situations` key.

```yaml
situations:
  seal-wear-fault:
    kind: Fault
    id: FLT-001
    description: The pump seal wears beyond the tolerance
    relevantTo: [fuel-pump]
  leakage-error:
    kind: Error
    description: The measured flow diverges from the demanded flow
    causes: [seal-wear-fault]
  fuel-starvation-hazard:
    kind: Hazard
    id: HAZ-001
    description: The engine runs lean and may flame out in flight
    causes: [leakage-error]
    relevantTo: [fuel-pump, fuel-lines]
    violates:
      - 'REQ-12: the fuel supply must remain within the envelope for the full flight'
    controllingMeasures:
      seal-inspection:
        kind: Prevention
        description: Inspect the seal at every maintenance interval
        affects: [occurrence]
      filter-redundancy:
        kind: Mitigation
        description: A redundant filter limits the contamination reaching the pump
        affects: [severity]
      flow-monitor:
        kind: Detection
        description: The flow monitor alarms on divergence
        affects: [detectability]
```
