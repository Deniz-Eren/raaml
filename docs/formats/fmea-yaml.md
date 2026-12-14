# FMEA YAML Format

## Purpose

Define the FMEA YAML format of raaml and its mapping to the OMG RAAML metamodel. The format expresses one Failure Mode and Effects Analysis item per YAML file and aligns with the RAAML 1.1 (formal/24-12-01) metamodel packages: the FMEA Library (`FMEALib.xmi`), the FMEA Profile (`FMEA.xmi`), the General Concepts Library (`GeneralRAAMLLib.xmi`), the General RAAML Profile (`GeneralRAAML.xmi`), and the Core RAAML Profile (`CoreRAAML.xmi`). The mapping table below is normative. Every YAML field maps to a RAAML metamodel element, and the conformance work recorded in [TASKS.md](../TASKS.md) verifies the alignment against the fetched specification files. The representation decisions are in [ADR-12](../DECISIONS.md).

## Structure

The document has the file model, the document structure, the item definition, the failure mode definition, the cause and effect definitions, the risk priority number semantics, the well-formedness rules, the mapping table to the OMG metamodel, and a complete example.

## Formatting Rules

- The `kind` values are metamodel element names verbatim: the seven function failure classes of `FMEALib.xmi`. Do not translate, shorten, or lowercase them.
- Every field in this document maps to a metamodel element in the mapping table. A field without a metamodel counterpart is documented as document identification.
- YAML analysis files carry the copyright header required by [CONVENTIONS.md](../CONVENTIONS.md).

---

## File Model

One YAML file is one `FMEAItem` instance. As the `AbstractFMEAItem` class defines, an item is "a scenario (more specifically - AbstractRisk scenario) composed of a failure mode, (potentially multiple) cause(s) and effect(s). It stores assessed and mitigated risk priority numbers." The `FMEAItem` class specializes `AbstractFMEAItem` with the Real implementation of the quantitative attributes.

The metamodel has no container class that groups several FMEA items, so one file holds exactly one item, as the FTA format holds exactly one tree ([fta-yaml.md](fta-yaml.md)). A multi-item study is a set of FMEA YAML files.

Cause, effect, and failure mode names are unique within the file. Every reference between elements uses the exact name as the key. Kebab-case names are recommended.

## Document Structure

The document has six top-level keys. Unknown keys are not permitted; the format is closed.

| Key | Required | Maps to | Meaning |
|---|---|---|---|
| `format` | yes | document identification, no metamodel counterpart | The format version string, `fmea-1.0` for this definition |
| `item` | yes | `FMEAItem` class instance | The analyzed item: name, description, and identifier |
| `failureMode` | yes | `AbstractFMEAItem.failureMode` (composite association, type `FailureMode`) | The failure mode of the item that is reached if the system element fails |
| `causes` | no | `AbstractFMEAItem.cause` (composite association, type `Cause`, 0 to many, ordered) | Map from cause name to cause definition; optional when no cause is recorded |
| `effects` | no | `AbstractFMEAItem.finalEffect` (composite association, type `Effect`, 0 to many) | Map from effect name to effect definition; optional when no effect is recorded |
| `rpn` | no | `AbstractFMEAItem.calculation` (composite association, type `RPNCalculation`) and `FMEAItem.RPN` | The recorded risk priority number and its history |

The `causes` entries keep their document order; the `cause` association is ordered (`isOrdered`), and the format preserves that order.

## Item

The `item` block is the `FMEAItem` instance itself. In the OMG tooling representation, an item is a SysML block to which the `FMEAItem` profile stereotype (FMEA.xmi) applies. The constraint `FMEAItemIsAbstractFMEAItem` requires that the stereotyped class specializes `AbstractFMEAItem`; the YAML format satisfies this by construction, because the `item`, `failureMode`, `causes`, and `effects` blocks together are exactly the structure of `AbstractFMEAItem`.

| Field | Required | Maps to | Meaning |
|---|---|---|---|
| `name` | yes | `FMEAItem` instance name (UML `NamedElement`) | The item name, a non-empty string |
| `description` | no | element documentation (UML `NamedElement`) | Free text describing the item |
| `id` | no | `IDCarrier` stereotype, `Id` extension property (String) (CoreRAAML.xmi) | A human-readable identification string, for example a part number |

## Failure Mode

The `failureMode` block is the one `FailureMode` instance the item composes. As the metamodel comment states, it "represents the failure mode which is reached if a system element fails." The `FailureMode` class defines "the detectability property with the type Real"; "a failure is an instance of a FailureMode."

The `kind` field names one of the seven function failure classes of the FMEA Library. The class documentation gives the meaning:

| `kind` value | FMEA Library class | Meaning (class documentation) |
|---|---|---|
| `LossOfFunction` | `LossOfFunction` | Loss of function; the function is inoperable, or suddenly fails |
| `PartialFunction` | `PartialFunction` | Partial function or loss of performance |
| `IntermittentFunction` | `IntermittentFunction` | Intermittent function or the random stops and starts of a function |
| `DelayedFunction` | `DelayedFunction` | Delayed function or function operating after an unintended time interval |
| `ExceedingFunction` | `ExceedingFunction` | Function exceeding the acceptable operational performance |
| `DegradationOfFunction` | `DegradationOfFunction` | Degradation of function or loss of function over time |
| `UnintendedFunction` | `UnintendedFunction` | Unintended function; operating at the wrong time, with unintended direction, or unequal performance |

All seven classes are abstract in `FMEALib.xmi`; they are the root classes from which method developers derive more specific kinds. The format uses them directly as the kind values, as the FTA format uses the `Event` subclasses directly.

Failure mode fields:

| Field | Required | Maps to | Meaning |
|---|---|---|---|
| `kind` | yes | one of the seven `FailureMode` subclasses above | The function failure kind from the table |
| `description` | no | element documentation (UML `NamedElement`) | Free text describing the failure mode |
| `detectability` | no | `FailureMode.detectability` (Real) | The detectability rating of the failure mode; see [Risk Priority Number Semantics](#risk-priority-number-semantics) |
| `premitigationDetectabilities` | no | `FailureMode.premitigationDetectabilities` (Real, 0 to many) | The detectability ratings before mitigation; an ordered list of numbers |

## Causes

Each entry in `causes` is one `Cause` instance. As the metamodel comment states, a cause "represents the cause of the failure of a system element." The `Cause` class "defines the occurrence property with the type Real." The library defines no cause subclasses; the `Cause` class documentation invites method developers to derive specific kinds, and the `description` field carries that semantics in this format.

| Field | Required | Maps to | Meaning |
|---|---|---|---|
| `description` | no | element documentation (UML `NamedElement`) | Free text describing the cause |
| `occurrence` | no | `Cause.occurrence` (Real) | The occurrence rating of the cause; see [Risk Priority Number Semantics](#risk-priority-number-semantics) |
| `premitigationOccurrences` | no | `Cause.premitigationOccurrences` (Real, 0 to many) | The occurrence ratings before mitigation; an ordered list of numbers |

## Effects

Each entry in `effects` is one `Effect` instance. As the metamodel comment states, an effect "occurs on the system border." The `Effect` class "defines the severity property with the type Real." The library defines no effect subclasses in the FMEA context; the `description` field carries the specific semantics. The `Loss` class (an unacceptable effect that should be prevented, such as loss of human life) specializes `AbstractEffect`; a loss is recorded as an effect whose description names the loss.

| Field | Required | Maps to | Meaning |
|---|---|---|---|
| `description` | no | element documentation (UML `NamedElement`) | Free text describing the effect |
| `severity` | no | `Effect.severity` (Real) | The severity rating of the effect; see [Risk Priority Number Semantics](#risk-priority-number-semantics) |
| `premitigationSeverities` | no | `Effect.premitigationSeverities` (Real, 0 to many) | The severity ratings before mitigation; an ordered list of numbers |

## Risk Priority Number Semantics

The `rpn` block records the risk priority number of the item. The `RPNCalculation` class defines "a formula for RPN calculation. This implementation uses multiplication of Occurrence x Detectability x Severity to calculate RPN," and its constraint states the formula verbatim: `RPN=SEV*DET*OCC`. The `FMEAItem.RPN` attribute "ranks the risk of the FMEA item" and "is a specialization of AbstractRisk::score."

| Field | Required | Maps to | Meaning |
|---|---|---|---|
| `RPN` | no | `RPNCalculation.RPN` / `FMEAItem.RPN` (Real) | The recorded risk priority number; derived from the ratings, may be recorded after evaluation |
| `previousRPNValues` | no | `FMEAItem.previousRPNValues` (Real, 0 to many, ordered) | The assessed risk priority numbers before mitigating the risk of the failure; an ordered list of numbers, newest last |

The formula inputs are the ratings stated once at their elements: `OCC` from `causes.*.occurrence`, `DET` from `failureMode.detectability`, and `SEV` from `effects.*.severity`. The metamodel does not fix the aggregation across multiple causes or effects; that is a method choice of the evaluator, recorded in the analysis documentation. The instance validator checks the formula where it is decidable: when the item has exactly one cause, one failure mode rating, and one effect, a recorded `RPN` must equal `SEV × DET × OCC`.

The `premitigation*` fields carry the pre-mitigation ratings, so the evaluator can compute the mitigated and unmitigated risk numbers, as the `AbstractFMEAItem` documentation states: "It stores assessed and mitigated risk priority numbers." The metamodel does not constrain the ranges of `occurrence`, `detectability`, `severity`, and `RPN`; they are Real numbers. The rating scale (for example, a 1 to 10 scale or a probability from 0 to 1) is a user choice, consistent within one study.

## Well-Formedness Rules

The instance validator (see [TASKS.md](../TASKS.md)) checks these rules on every FMEA YAML file:

1. The top-level keys are exactly a subset of `format`, `item`, `failureMode`, `causes`, `effects`, and `rpn`; `format`, `item`, and `failureMode` are required. No other keys are permitted.
2. `item.name` is a non-empty string; `item.id`, when present, is a string.
3. `failureMode.kind` is one of the seven function failure class names. `failureMode` is present, because the FMEA method requires the failure mode of the item.
4. `causes` and `effects`, when present, are not empty maps. Their keys are unique within the file.
5. `occurrence`, `detectability`, `severity`, and `RPN`, when present, are numbers. The `premitigation*` fields and `previousRPNValues`, when present, are lists of numbers.
6. When the item has exactly one cause with `occurrence`, the failure mode with `detectability`, and one effect with `severity`, a recorded `rpn.RPN` equals the product `severity × detectability × occurrence` within floating-point tolerance.
7. No unknown keys appear in any block; the format is closed at every level.

## Mapping to the OMG Metamodel

The mapping table lists every YAML field and its metamodel element. The element names are from the fetched `FMEALib.xmi`, `FMEA.xmi`, `GeneralRAAMLLib.xmi`, `GeneralRAAML.xmi`, and `CoreRAAML.xmi` files.

| YAML field | Metamodel element | File |
|---|---|---|
| `item` | `FMEAItem` class; `FMEAItem` profile stereotype with constraint `FMEAItemIsAbstractFMEAItem`; in tooling a SysML block marked with the `Item` stereotype | FMEALib.xmi, FMEA.xmi, GeneralRAAML.xmi |
| `item.name`, `item.description` | `FMEAItem` instance name and documentation (UML `NamedElement`) | UML.xmi |
| `item.id` | `IDCarrier` stereotype, `Id` extension property (String) | CoreRAAML.xmi |
| `failureMode` | `AbstractFMEAItem.failureMode` (composite association, type `FailureMode`); the `FailureMode` profile stereotype distinguishes failure modes from other situations in tooling | FMEALib.xmi, GeneralRAAML.xmi |
| `failureMode.kind` | one of the `FailureMode` subclasses: `LossOfFunction`, `PartialFunction`, `IntermittentFunction`, `DelayedFunction`, `ExceedingFunction`, `DegradationOfFunction`, `UnintendedFunction` | FMEALib.xmi |
| `failureMode.description` | element documentation (UML `NamedElement`) | UML.xmi |
| `failureMode.detectability` | `FailureMode.detectability` (Real) | GeneralRAAMLLib.xmi |
| `failureMode.premitigationDetectabilities` | `FailureMode.premitigationDetectabilities` (Real, 0 to many) | GeneralRAAMLLib.xmi |
| `causes.<name>` | `AbstractFMEAItem.cause` (composite association, type `Cause`, 0 to many, ordered); a `Cause` instance | FMEALib.xmi, GeneralRAAMLLib.xmi |
| `causes.*.description` | element documentation (UML `NamedElement`) | UML.xmi |
| `causes.*.occurrence` | `Cause.occurrence` (Real) | GeneralRAAMLLib.xmi |
| `causes.*.premitigationOccurrences` | `Cause.premitigationOccurrences` (Real, 0 to many) | GeneralRAAMLLib.xmi |
| `effects.<name>` | `AbstractFMEAItem.finalEffect` (composite association, type `Effect`, 0 to many); an `Effect` instance, or a `Loss` instance for an unacceptable effect | FMEALib.xmi, GeneralRAAMLLib.xmi |
| `effects.*.description` | element documentation (UML `NamedElement`) | UML.xmi |
| `effects.*.severity` | `Effect.severity` (Real) | GeneralRAAMLLib.xmi |
| `effects.*.premitigationSeverities` | `Effect.premitigationSeverities` (Real, 0 to many) | GeneralRAAMLLib.xmi |
| `rpn` | `AbstractFMEAItem.calculation` (composite association, type `RPNCalculation`) | FMEALib.xmi |
| `rpn.RPN` | `RPNCalculation.RPN` / `FMEAItem.RPN` (Real); specializes `AbstractRisk.score` | FMEALib.xmi, GeneralRAAMLLib.xmi |
| `rpn.previousRPNValues` | `FMEAItem.previousRPNValues` (Real, 0 to many, ordered) | FMEALib.xmi |
| `format` | document identification; no metamodel counterpart | — |

Metamodel elements without a YAML field, recorded here so the conformance checker can account for them:

- `AbstractFMEAItem.harmPotential` and the `Hazard` class: the FMEA Library redefines `harmPotential` with multiplicity [0] and the comment "Pre-existing risk. Not used in FMEA method, therefore redefined in this library with multiplicity [0]". The FMEA format therefore has no hazard field; the effects carry the consequence semantics. See [ADR-12](../DECISIONS.md).
- `Scenario.scenarioStep`, `AbstractRisk.trigger`, and `AbstractRisk.harm`: the inherited scenario structure has no FMEA counterpart; the FMEA Library fixes the scenario shape to failure mode, causes, and effects through the composite associations above.
- `RPNCalculation.OCC`, `RPNCalculation.DET`, and `RPNCalculation.SEV`: the formula inputs are stated once at `Cause.occurrence`, `FailureMode.detectability`, and `Effect.severity`; the calculation block receives them at evaluation.
- The `RPN=SEV*DET*OCC` constraint body: the format records the calculation rule for the evaluator, as the FTA format does for the gate calculations.

## Example

A small analysis: the fuel pump loses its function. Seal wear is the cause; the engine flameout at the system border is the effect. The ratings use a 1 to 10 scale for detectability and severity and a probability for occurrence.

```yaml
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
format: fmea-1.0
item:
  name: fuel-pump
  description: The engine fuel pump that delivers fuel at the required pressure
  id: FP-001
failureMode:
  kind: LossOfFunction
  description: The pump delivers no fuel
  detectability: 6
  premitigationDetectabilities: [8]
causes:
  seal-wear:
    description: The pump seal wears out and leaks
    occurrence: 0.002
    premitigationOccurrences: [0.004]
effects:
  engine-flameout:
    description: The engine stops producing thrust; Loss of thrust in flight
    severity: 9
    premitigationSeverities: [9]
rpn:
  RPN: 0.108
  previousRPNValues: [0.288]
```

The recorded `RPN` is `9 × 6 × 0.002 = 0.108`, and the pre-mitigation value `0.288` is `9 × 8 × 0.004`, the assessed risk priority number before mitigation.