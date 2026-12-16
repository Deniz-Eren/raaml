# Diagram Notation Reference

## Purpose

Define the diagram notation for rendering FTA and FMEA analyses as HTML, Mermaid, and Markdown. The notation specifies the symbol for each event kind, gate kind, transfer node, and FMEA element, the layout rules for the FTA tree and the FMEA chain, and the embedding rules for each output format. The symbol library in `src/raaml/symbols/` implements this notation with original SVG designs that follow the documented geometry of the OMG RAAML specification. The representation decisions are in [ADR-21](../DECISIONS.md) (renderer approach) and [ADR-22](../DECISIONS.md) (symbol provenance and licensing).

## Structure

The document has the symbol geometry, the FTA event symbols, the FTA gate symbols, the transfer node symbols, the FMEA element symbols, the FTA tree layout, the FMEA chain layout, the output format rules, and the legend and identification requirements.

## Formatting Rules

- The symbol geometry follows the OMG RAAML specification conventions: 96x96 canvas, stroke `#000000`, width 3.
- Symbols for kinds that carry no OMG stereotype icon use documented raaml conventions and are marked as raaml conventions in the legend.
- The layout is deterministic: identical input produces byte-identical output.
- The renderer validates every analysis file with the instance validator (ADR-17) before rendering.

---

## Symbol Geometry

All symbols use the 96x96 canvas dimensions and the stroke conventions of the OMG RAAML specification:

- **Canvas**: 96x96 pixels (viewBox `0 0 96 96`)
- **Stroke color**: `#000000`
- **Stroke width**: 3
- **Fill**: none (transparent) unless the symbol design requires a fill
- **Text**: sans-serif, size 12, centered in the symbol when a label is needed

The OMG RAAML specification embeds 14 SVG stereotype icons as hex-encoded `uml:Image` content in the fetched XMI files: 13 in `FTA.xmi` (five event kinds, all seven gate kinds, and TransferIn) and one in `GeneralRAAML.xmi` (UndevelopedEvent). The symbol library holds original designs that implement the documented notation geometry without copying the OMG artwork, under the license terms recorded in [ADR-22](../DECISIONS.md).

## FTA Event Symbols

The FTA format defines eight event kinds. The table lists each kind, its symbol file, the OMG icon status, and the symbol geometry.

| Event kind | Symbol file | OMG icon | Symbol geometry | Notes |
|---|---|---|---|---|
| `TopEvent` | `top-event.svg` | No icon in specification | Rounded rectangle, 72x48, stroke width 3, raaml convention | The top event is the root of the fault tree; the rounded rectangle with thick border marks it as the analysis target |
| `BasicEvent` | `basic-event.svg` | Yes (FTA.xmi) | Circle, radius 24, centered, stroke width 3 | Standard FTA basic event symbol: a circle with no fill |
| `ConditionalEvent` | `conditional-event.svg` | Yes (FTA.xmi) | Ellipse, 60x36, centered, stroke width 3 | Flat ellipse shape; the conditional event represents a condition that must be met |
| `DormantEvent` | `dormant-event.svg` | Yes (FTA.xmi) | Half-circle on top of a rectangle, 48x48, stroke width 3, dashed bottom border | Dormant events are latent failures discovered by periodic tests; the dashed border indicates the dormant state |
| `HouseEvent` | `house-event.svg` | Yes (FTA.xmi) | Pentagon (house shape), 48x48, stroke width 3 | The house event symbol is a pentagon with the point up; it can be set to occur or not occur |
| `IntermediateEvent` | `intermediate-event.svg` | No icon in specification | Rectangle, 60x36, stroke width 3, raaml convention | The intermediate event is developed by gates; the plain rectangle marks it as an intermediate node |
| `UndevelopedEvent` | `undeveloped-event.svg` | Yes (GeneralRAAML.xmi) | Circle with dashed border, radius 24, centered, stroke width 3 | The undeveloped event is not developed further; the dashed border indicates the undeveloped state |
| `ZeroEvent` | `zero-event.svg` | No icon in specification | Circle with a diagonal line through it, radius 24, centered, stroke width 3, raaml convention | The zero event never occurs; the diagonal line marks it as impossible |

**OMG icon status**: The 14 OMG stereotype icons are embedded as hex-encoded SVG content in the fetched XMI files. The symbol library implements original designs that match the documented geometry. The symbol conformance check (a later task) verifies the geometry alignment at runtime when the reference files are present.

## FTA Gate Symbols

The FTA format defines seven gate kinds. The table lists each kind, its symbol file, the OMG icon status, and the symbol geometry.

| Gate kind | Symbol file | OMG icon | Symbol geometry | Notes |
|---|---|---|---|---|
| `AND` | `and-gate.svg` | Yes (FTA.xmi) | Curved body (flat top, curved bottom), 60x36, stroke width 3 | The AND gate output occurs if all inputs occur; the curved body is the standard FTA AND gate symbol |
| `OR` | `or-gate.svg` | Yes (FTA.xmi) | Curved body (pointed top, curved bottom), 60x36, stroke width 3 | The OR gate output occurs if at least one input occurs; the pointed top is the standard FTA OR gate symbol |
| `XOR` | `xor-gate.svg` | Yes (FTA.xmi) | Curved body (pointed top with a small arc, curved bottom), 60x36, stroke width 3 | The XOR gate output occurs if exactly one input occurs; the small arc distinguishes it from the OR gate |
| `SEQ` | `seq-gate.svg` | Yes (FTA.xmi) | Curved body with an arrow inside, 60x36, stroke width 3 | The SEQ gate requires inputs in a specific sequence; the arrow indicates the sequence order |
| `INHIBIT` | `inhibit-gate.svg` | Yes (FTA.xmi) | Curved body with a circle inside, 60x36, stroke width 3 | The INHIBIT gate requires an enabling condition; the circle represents the condition |
| `MAJORITY_VOTE` | `majority-vote-gate.svg` | Yes (FTA.xmi) | Curved body with an "M" inside, 60x36, stroke width 3 | The MAJORITY_VOTE gate requires at least `m` inputs; the "M" marks the majority vote |
| `NOT` | `not-gate.svg` | Yes (FTA.xmi) | Bowtie (two triangles meeting at a point), 48x36, stroke width 3 | The NOT gate inverts the input; the bowtie is the standard inverter symbol |

## Transfer Node Symbols

The FTA format defines two transfer node kinds for developing a tree further in a separate file.

| Transfer node | Symbol file | OMG icon | Symbol geometry | Notes |
|---|---|---|---|---|
| `TransferIn` | `transfer-in.svg` | Yes (FTA.xmi) | Circle, radius 18, centered, stroke width 3 | The TransferIn node references another tree; the circle is the standard transfer symbol |
| `TransferOut` | `transfer-out.svg` | No icon in specification | Circle with dashed border, radius 18, centered, stroke width 3, raaml convention | The TransferOut node marks a tree as part of another tree; the dashed circle distinguishes it from TransferIn |

**Transfer node labels**: Transfer nodes are labeled with the target file reference (for TransferIn) or the source file name (for TransferOut). The label is rendered as text below the symbol, size 10, centered.

## FMEA Element Symbols

The FMEA format defines five element types. FMEA is a tabular method in RAAML and has no graphical notation in the metamodel; the symbols are raaml conventions for the left-to-right cause-item-effect chain layout.

| FMEA element | Symbol file | OMG icon | Symbol geometry | Notes |
|---|---|---|---|---|
| `Item` | `fmea-item.svg` | No icon in specification | Rectangle, 72x48, stroke width 3, raaml convention | The item is the component or function under analysis; the rectangle marks it as the central node |
| `FailureMode` | `fmea-failure-mode.svg` | No icon in specification | Diamond (rhombus), 60x36, centered, stroke width 3, raaml convention | The failure mode is the way the item fails; the diamond marks it as a decision or state node |
| `Cause` | `fmea-cause.svg` | No icon in specification | Rounded rectangle, 60x36, stroke width 3, raaml convention | The cause is a preceding event or condition; the rounded rectangle matches the top event style |
| `Effect` | `fmea-effect.svg` | No icon in specification | Rounded rectangle, 60x36, stroke width 3, raaml convention | The effect is a following consequence; the rounded rectangle matches the cause style |
| `RPN` | `fmea-rpn.svg` | No icon in specification | No symbol; rendered as text annotation | The RPN (Risk Priority Number) is recorded as a text annotation on the item node, not as a separate symbol |

**FMEA annotations**: The item node carries the failure mode kind as a label below the symbol. The RPN is rendered as a text annotation inside the item rectangle, below the failure mode label.

## FTA Tree Layout

The FTA tree layout is a top-down layered tree with deterministic positioning:

1. **Root**: The top event is at the root (top center of the diagram).
2. **Levels**: Gates and events alternate in levels below the top event:
   - Level 0: Top event
   - Level 1: Gates that produce the top event
   - Level 2: Events that are inputs to those gates
   - Level 3: Gates that produce those events
   - ... and so on
3. **Sibling order**: Sibling nodes (events or gates at the same level under the same parent) follow the document order of the `events` and `gates` maps in the YAML file.
4. **Horizontal spacing**: Nodes at the same level are spaced evenly horizontally. The horizontal gap is 24 pixels between node centers.
5. **Vertical spacing**: Levels are spaced 96 pixels vertically (one symbol height plus a gap).
6. **Edges**: Edges connect the output of a gate to its input events, and the inputs of a gate to the events they reference. Edges are straight lines with arrowheads pointing from cause to effect (from gate to event, or from event to gate).
7. **Transfer nodes**: Transfer nodes are rendered as their symbol with the target file reference as a label. The renderer does not chase references into other files; each file is rendered independently.
8. **Canvas size**: The canvas width is determined by the widest level; the canvas height is determined by the number of levels. The minimum canvas size is 96x96.

**Determinism**: The layout is deterministic. Identical input produces byte-identical output. No random seeds, no time-dependent identifiers, and no hash-order iteration are used.

## FMEA Chain Layout

The FMEA chain layout is a left-to-right chain with deterministic positioning:

1. **Chain order**: The causes are on the left, the item node is in the center, and the effects are on the right.
2. **Causes**: The causes are arranged vertically on the left side, in document order (top to bottom). Each cause is connected to the item node with an edge.
3. **Item node**: The item node is at the center of the diagram. It carries the failure mode kind as a label below the symbol. The RPN is rendered as a text annotation inside the item rectangle.
4. **Effects**: The effects are arranged vertically on the right side, in document order (top to bottom). Each effect is connected to the item node with an edge.
5. **Horizontal spacing**: The causes, item, and effects are spaced 144 pixels horizontally (one symbol width plus a gap). The item is at x=144, the causes at x=0, and the effects at x=288.
6. **Vertical spacing**: Nodes in the same column (causes or effects) are spaced 72 pixels vertically (one symbol height plus a gap). The item node is centered vertically relative to its causes and effects.
7. **Edges**: Edges connect the causes to the item node, and the item node to the effects. Edges are straight lines with arrowheads pointing from cause to effect.
8. **Canvas size**: The canvas width is 384 pixels (three columns); the canvas height is determined by the tallest column (causes or effects). The minimum canvas height is 96 pixels.

**Determinism**: The layout is deterministic. Identical input produces byte-identical output. No random seeds, no time-dependent identifiers, and no hash-order iteration are used.

## Output Format Rules

The renderer emits three self-contained output formats: HTML, Mermaid, and Markdown. Each format has specific rules for embedding the symbols and the layout.

### HTML Output

The HTML output is a standalone HTML document with inline SVG:

- **Structure**: The document has a `<head>` section with the analysis identification (name, description, source file) and a `<body>` section with the diagram and the symbol legend.
- **SVG embedding**: Each symbol is embedded as an inline `<svg>` element with the `viewBox` attribute set to `0 0 96 96`. The symbol content is inlined, not referenced as an external file.
- **Layout**: The nodes are positioned absolutely using `x` and `y` coordinates in the SVG `<g>` (group) elements. The edges are drawn as `<line>` or `<path>` elements with arrowheads.
- **Legend**: The legend is a table at the bottom of the document, listing each symbol used in the diagram with its kind and a description. Symbols that are raaml conventions are marked with "(raaml convention)" in the legend.
- **No JavaScript**: The HTML document has no JavaScript. It renders offline and in any browser.
- **No external assets**: The HTML document has no external CSS or JavaScript files. All styles are inline or in a `<style>` block in the `<head>`.

### Mermaid Output

The Mermaid output is Mermaid flowchart code only:

- **Structure**: The output is a Mermaid flowchart with `graph TD` (top-down) for FTA and `graph LR` (left-to-right) for FMEA.
- **Symbol mapping**: Standard Mermaid shapes cannot express the house event, the curved gate bodies of AND, OR, XOR, and SEQ, the bowtie NOT, or the flat ellipse of the conditional event. The Mermaid emitter maps each kind to the closest standard shape:
  - BasicEvent, UndevelopedEvent, ZeroEvent → `circle`
  - ConditionalEvent → `ellipse`
  - HouseEvent → `hexagon` (closest to pentagon)
  - TopEvent, IntermediateEvent → `rectangle`
  - DormantEvent → `rectangle` with a note
  - AND, OR, XOR, SEQ, INHIBIT, MAJORITY_VOTE → `rect` with a label
  - NOT → `triangle` (closest to bowtie)
  - TransferIn → `circle`
  - TransferOut → `circle` with a dashed style
  - FMEA elements → `rectangle` or `diamond` as appropriate
- **Exact symbol fidelity**: The exact symbol fidelity is carried by the HTML output. The Mermaid output is a simplified representation for Markdown renderers that support Mermaid.
- **No mermaid.js**: The package does not bundle mermaid.js. The Mermaid output is code only; the user's Markdown renderer must support Mermaid to render the diagram.

### Markdown Output

The Markdown output is a self-contained Markdown document:

- **Structure**: The document has a heading with the analysis name, a description paragraph, a Mermaid code block, a legend table, and the analysis identification (name, description, source file).
- **Mermaid block**: The Mermaid code block is fenced with ```mermaid and contains the Mermaid flowchart code from the Mermaid output format.
- **Legend table**: The legend table is the same as the HTML legend, listing each symbol used in the diagram with its kind and a description. Symbols that are raaml conventions are marked with "(raaml convention)" in the legend.
- **Analysis identification**: The analysis identification is a definition list at the bottom, with the analysis name, description, and source file.
- **No external files**: The Markdown document is self-contained. It does not reference external SVG files or images.

## Legend and Identification

Every rendered diagram carries the symbol legend and the analysis identification:

### Symbol Legend

The legend is a table with three columns:

| Symbol | Kind | Description |
|---|---|---|
| [SVG symbol] | [kind name] | [description from the symbol table] |

The legend lists only the symbols used in the diagram. Symbols that are raaml conventions (marked "No icon in specification" in the symbol tables) are labeled with "(raaml convention)" in the Kind column.

### Analysis Identification

The analysis identification is rendered as:

- **HTML**: A `<div>` with the class `analysis-identification` at the bottom of the `<body>`, containing the analysis name, description, and source file.
- **Mermaid**: A comment at the top of the Mermaid code with the analysis name and source file.
- **Markdown**: A definition list at the bottom with the analysis name, description, and source file.

The source file is the path to the YAML analysis file that was rendered.

---

## Example

An example of a rendered FTA diagram is in `examples/` (a later task). The example shows the HTML, Mermaid, and Markdown outputs for a small fault tree with basic events, an OR gate, and a top event.