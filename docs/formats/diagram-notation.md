# Diagram Notation Reference

## Purpose

Define the diagram notation for rendering FTA and FMEA analyses as HTML, Mermaid, and Markdown. The notation specifies the symbol for each event kind, gate kind, transfer node, and FMEA element, the layout rules for the FTA tree and the FMEA chain, and the embedding rules for each output format. The symbol library in `src/raaml/symbols/` implements this notation with original SVG designs that reproduce the documented geometry of the OMG RAAML specification stereotype icons. The representation decisions are in [ADR-21](../DECISIONS.md) (renderer approach) and [ADR-22](../DECISIONS.md) (symbol provenance and licensing).

## Structure

The document has the symbol geometry, the FTA event symbols, the FTA gate symbols, the transfer node symbols, the FMEA element symbols, the FTA tree layout, the FMEA chain layout, the output format rules, and the legend and identification requirements.

## Formatting Rules

- The symbol geometry follows the OMG RAAML specification conventions: 96x96 canvas, stroke `#000000`, width 3.
- The geometry of every OMG-backed symbol is verified against the decoded OMG stereotype icon (shape, coordinates, stroke, canvas), not reproduced from a prose description. The verification is productized as the symbol conformance check `scripts/check-symbols.py` (a later task in [TASKS.md](../TASKS.md)).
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
- **Text**: sans-serif, size 10, used for the transfer-target and failure-mode labels (below the symbol) and the RPN annotation (inside the item box); the symbol files themselves carry no text

**Directory structure**: the symbols live in `src/raaml/symbols/fta/` (17 FTA symbols) and `src/raaml/symbols/fmea/` (4 FMEA symbols). The subdirectory per analysis records which notation each symbol belongs to, so no filename prefix is needed and there are no naming collisions between the two notations.

**Verified OMG icon inventory**: the OMG RAAML specification embeds 14 SVG stereotype icons as hex-encoded `uml:Image` content in the fetched XMI files: 13 in `FTA.xmi` (the five event kinds BasicEvent, ConditionalEvent, DormantEvent, HouseEvent, ZeroEvent; all seven gate kinds; and TransferIn) and one in `GeneralRAAML.xmi` (the Undeveloped stereotype). TopEvent, IntermediateEvent, TransferOut, and every FMEA element carry no OMG icon. The geometry in the tables below is the geometry of the decoded OMG icons, verified shape-for-shape; the raaml-convention symbols are original designs that follow the same 96x96 canvas and stroke conventions.

**Provenance**: the symbol library holds original designs that implement the documented notation geometry without copying the OMG artwork, under the license terms recorded in [ADR-22](../DECISIONS.md). One documented representation difference: the MAJORITY_VOTE "M" is drawn by OMG as a filled glyph; raaml draws an original skeletal letterform (a polyline) to avoid copying the OMG glyph artwork. The symbol conformance check reports this as an expected difference, not a failure.

## FTA Event Symbols

The FTA format defines eight event kinds. The table lists each kind, its symbol file, the OMG icon status, and the verified symbol geometry.

| Event kind | Symbol file | OMG icon | Symbol geometry | Notes |
|---|---|---|---|---|
| `TopEvent` | `fta/top-event.svg` | No icon in specification | Rounded rectangle 72x48 at (12,24), corner radius 8, raaml convention | The top event is the root of the fault tree; the rounded rectangle marks it as the analysis target |
| `BasicEvent` | `fta/basic-event.svg` | Yes (FTA.xmi) | Circle, center (48,48), radius 41 | Standard FTA basic event symbol: a circle with no fill |
| `ConditionalEvent` | `fta/conditional-event.svg` | Yes (FTA.xmi) | Ellipse, center (48,48), radius-x 41, radius-y 23 | Flat ellipse shape; the conditional event represents a condition that must be met |
| `DormantEvent` | `fta/dormant-event.svg` | Yes (FTA.xmi) | Two concentric diamonds: outer (48,75)(5,48)(48,21)(91,48), inner (48,64.3)(22,48)(48,31.7)(74,48) | Dormant events are latent failures discovered by periodic tests; the double diamond is the OMG dormant symbol |
| `HouseEvent` | `fta/house-event.svg` | Yes (FTA.xmi) | House pentagon (80.8,89)(15.2,89)(15.2,35.7)(48,7)(80.8,35.7) | The house event symbol is a house-shaped pentagon with the apex up; it can be set to occur or not occur |
| `IntermediateEvent` | `fta/intermediate-event.svg` | No icon in specification | Rectangle 72x48 at (12,24), raaml convention | The intermediate event is developed by gates; the plain rectangle marks it as an intermediate node |
| `UndevelopedEvent` | `fta/undeveloped-event.svg` | Yes (GeneralRAAML.xmi) | Single diamond (48,74.967)(5,48)(48,21.033)(91,48) | The undeveloped event is not developed further; the single diamond is the OMG undeveloped symbol |
| `ZeroEvent` | `fta/zero-event.svg` | Yes (FTA.xmi) | House pentagon (80.8,89)(15.2,89)(15.2,35.7)(48,7)(80.8,35.7) plus a diagonal line (15.2,35.7) to (80.8,89) | The zero event never occurs; the diagonal slash through the house marks it as impossible |

**OMG icon status**: the 14 OMG stereotype icons are embedded as hex-encoded SVG content in the fetched XMI files. The symbol library implements original designs that reproduce the verified geometry. The symbol conformance check (`scripts/check-symbols.py`, a later task) verifies the geometry alignment at runtime when the reference files are present, and skips with a note when they are not.

## FTA Gate Symbols

The FTA format defines seven gate kinds. The table lists each kind, its symbol file, the OMG icon status, and the verified symbol geometry. The connector stubs are the short lines that mark where the inputs and output attach to the gate body.

| Gate kind | Symbol file | OMG icon | Symbol geometry | Notes |
|---|---|---|---|---|
| `AND` | `fta/and-gate.svg` | Yes (FTA.xmi) | Dome body: flat bottom at y=80, vertical sides up to y=44, semicircular top of radius 28 centered at (48,44), apex (48,16); connector stubs top (48,0)-(48,16), bottom-left (28,96)-(28,80), bottom-right (68,96)-(68,80) | The AND gate output occurs if all inputs occur; the flat-bottomed dome is the standard FTA AND gate symbol |
| `OR` | `fta/or-gate.svg` | Yes (FTA.xmi) | Curved shield: apex (48,16), curved sides down to (20,64.243) and (76,64.243), vertical sides down to y=80, curved bottom edge rising to (48,72); connector stubs top (48,0)-(48,16), bottom-left (28,96)-(28,76), bottom-right (68,96)-(68,76) | The OR gate output occurs if at least one input occurs; the curved shield is the standard FTA OR gate symbol |
| `XOR` | `fta/xor-gate.svg` | Yes (FTA.xmi) | OR shield body plus a caret polyline (76,80)(48,16)(20,80); the same three connector stubs as the OR gate | The XOR gate output occurs if exactly one input occurs; the caret distinguishes it from the OR gate |
| `SEQ` | `fta/seq-gate.svg` | Yes (FTA.xmi) | AND dome body plus a caret polyline (76,80)(48,16)(20,80); the same three connector stubs as the AND gate | The SEQ gate requires inputs in a specific sequence; the caret inside the dome indicates the sequence |
| `INHIBIT` | `fta/inhibit-gate.svg` | Yes (FTA.xmi) | Hexagon (43.856,16)(71.569,32)(71.569,64)(43.856,80)(16.144,64)(16.144,32); vertical input stub (43.856,0)-(43.856,16), vertical output stub (43.856,80)-(43.856,96), horizontal condition line (72.105,48)-(95.856,48) | The INHIBIT gate requires an enabling condition; the hexagon is the OMG inhibit symbol and the side line carries the condition |
| `MAJORITY_VOTE` | `fta/majority-vote-gate.svg` | Yes (FTA.xmi) | Dome body (curved top, bottom edge at y=89) plus an "M" glyph; raaml draws the M as a skeletal polyline (34,55)(34,33)(48,47)(62,33)(62,55) because OMG uses a filled glyph; no connector stubs | The MAJORITY_VOTE gate requires at least `m` inputs; the "M" marks the majority vote |
| `NOT` | `fta/not-gate.svg` | Yes (FTA.xmi) | Bowtie: two triangles meeting at (48,48), upper (48,48)(14.2,4.5)(81.8,4.5), lower (48,48)(14.2,91.5)(81.8,91.5) | The NOT gate inverts the input; the bowtie is the standard inverter symbol |

## Transfer Node Symbols

The FTA format defines two transfer node kinds for developing a tree further in a separate file.

| Transfer node | Symbol file | OMG icon | Symbol geometry | Notes |
|---|---|---|---|---|
| `TransferIn` | `fta/transfer-in.svg` | Yes (FTA.xmi) | Triangle (89,89)(7,89)(48,7) | The TransferIn node references another tree; the triangle is the standard transfer symbol |
| `TransferOut` | `fta/transfer-out.svg` | No icon in specification | Dashed triangle mirroring TransferIn (89,89)(7,89)(48,7), stroke-dasharray 6,4, raaml convention | The TransferOut node marks a tree as part of another tree; the dashed triangle distinguishes it from TransferIn |

**Transfer node labels**: Transfer nodes are labeled with the target file reference (for TransferIn) or the source file name (for TransferOut). The label is rendered as text below the symbol, size 10, centered.

## FMEA Element Symbols

The FMEA format is a tabular method in RAAML and has no graphical notation in the metamodel; the OMG specification carries no FMEA stereotype icons. The four FMEA symbols are therefore raaml conventions for the left-to-right cause-item-effect chain layout, and they follow the same 96x96 canvas and stroke conventions as the FTA symbols.

| FMEA element | Symbol file | OMG icon | Symbol geometry | Notes |
|---|---|---|---|---|
| `Item` | `fmea/item.svg` | No icon in specification | Rectangle 72x48 at (12,24), raaml convention | The item is the component or function under analysis; the rectangle marks it as the central node |
| `FailureMode` | `fmea/failure-mode.svg` | No icon in specification | Diamond (48,21)(75,48)(48,75)(21,48), raaml convention | The failure mode is the way the item fails; the diamond marks it as a state node |
| `Cause` | `fmea/cause.svg` | No icon in specification | Rounded rectangle 72x48 at (12,24), corner radius 10, raaml convention | The cause is a preceding event or condition; the rounded rectangle matches the top event style |
| `Effect` | `fmea/effect.svg` | No icon in specification | Rounded rectangle 72x48 at (12,24), corner radius 10, raaml convention | The effect is a following consequence; the rounded rectangle matches the cause style |
| `RPN` | (no symbol) | No icon in specification | No symbol; rendered as a text annotation inside the item box | The RPN (Risk Priority Number) is recorded as a text annotation on the item node, not as a separate symbol |

**Failure-mode kinds are labels, not shapes**: the seven failure-mode kinds (for example fatigue, corrosion, leakage) share the single `fmea/failure-mode.svg` diamond. FMEA has no OMG notation that distinguishes the kinds graphically, so raaml renders one diamond and prints the kind as the label below it. Inventing seven distinct shapes would fabricate a notation that no standard backs.

**FMEA annotations**: the failure-mode node carries the failure-mode kind as a label below the symbol (size 10, centered). The RPN is rendered as a text annotation inside the item rectangle, below the center of the box.

## FTA Tree Layout

The FTA tree layout is a top-down layered tree with deterministic positioning. The layout constants are `SYMBOL_SIZE = 96`, `FTA_H_PITCH = 120`, and `FTA_V_PITCH = 144` in `src/raaml/diagram.py`.

1. **Root**: the top event is at the root (top center of the diagram).
2. **Levels**: gates and events alternate in levels below the top event:
   - Level 0: top event
   - Level 1: gates that produce the top event
   - Level 2: events that are inputs to those gates
   - Level 3: gates that produce those events
   - ... and so on
3. **Sibling order**: sibling nodes (events or gates at the same level under the same parent) follow the document order of the `events` and `gates` maps in the YAML file.
4. **Horizontal spacing**: the horizontal pitch between the left edges of adjacent sibling nodes is 120 pixels (a 96-pixel symbol plus a 24-pixel gap). Each level is centered horizontally within the canvas width.
5. **Vertical spacing**: the vertical pitch from one level to the next is 144 pixels (a 96-pixel symbol plus a 48-pixel gap).
6. **Edges**: edges connect a gate to its input events and an event to the gate that consumes it. Edges are straight lines with arrowheads pointing from cause to effect. In the FTA tree an edge runs from the bottom of the upper node to the top of the lower node.
7. **Transfer nodes**: transfer nodes are rendered as their symbol with the target file reference as a label. The renderer does not chase references into other files; each file is rendered independently.
8. **Canvas size**: the canvas width is determined by the widest level (`max_count * 120 - 24`); the canvas height is determined by the number of levels (`(max_level + 1) * 144`). The minimum canvas size is 96x96.

**Determinism**: the layout is deterministic. Identical input produces byte-identical output. No random seeds, no time-dependent identifiers, and no hash-order iteration are used.

## FMEA Chain Layout

The FMEA chain layout is a left-to-right chain with deterministic positioning. The layout constants are `SYMBOL_SIZE = 96`, `FMEA_H_PITCH = 144`, and `FMEA_V_PITCH = 120` in `src/raaml/diagram.py`.

1. **Chain order**: the causes are on the left, the item node is in the center, and the effects are on the right.
2. **Causes**: the causes are arranged vertically on the left side at x=0, in document order (top to bottom). Each cause is connected to the item node with an edge.
3. **Item node**: the item node is at the center column, x=144. The failure-mode node sits below the item (at `item_y + 120`) and carries the failure-mode kind as its label. The RPN is rendered as a text annotation inside the item rectangle.
4. **Effects**: the effects are arranged vertically on the right side at x=288, in document order (top to bottom). Each effect is connected to the item node with an edge.
5. **Horizontal spacing**: the horizontal pitch between columns is 144 pixels (a 96-pixel symbol plus a 48-pixel gap). The causes are at x=0, the item at x=144, and the effects at x=288.
6. **Vertical spacing**: the vertical pitch between nodes in the same column (causes or effects) is 120 pixels (a 96-pixel symbol plus a 24-pixel gap). The causes and effects columns are each centered vertically within the canvas.
7. **Edges**: edges connect the causes to the item node, and the item node to the effects. Edges are straight lines with arrowheads pointing from cause to effect. A chain edge runs from the right of the source node to the left of the target node; the item-to-failure-mode edge runs vertically from the bottom of the item to the top of the failure mode.
8. **Canvas size**: the canvas width is 384 pixels (three columns); the canvas height is determined by the tallest of the cause/effect columns (`max_count * 120 - 24`) and the item-plus-failure-mode stack (216 pixels when a failure mode is present, 96 pixels otherwise), so the failure-mode node that hangs below the item is never clipped. The minimum canvas height is 96 pixels.

**Determinism**: the layout is deterministic. Identical input produces byte-identical output. No random seeds, no time-dependent identifiers, and no hash-order iteration are used.

## Output Format Rules

The renderer emits three self-contained output formats: HTML, Mermaid, and Markdown. Each format has specific rules for embedding the symbols and the layout.

### HTML Output

The HTML output is a standalone HTML document with inline SVG:

- **Structure**: the document has a `<head>` section with the analysis name as the `<title>` and an inline `<style>` block, and a `<body>` section with the analysis name as an `<h1>`, an optional description `<p>`, the diagram, and the symbol legend.
- **SVG embedding**: each symbol is embedded as a nested `<svg>` element positioned at the node's top-left corner (`x`, `y`) with `width` and `height` 96 and `viewBox` `0 0 96 96`. The symbol geometry is inlined from the symbol file, not referenced as an external file.
- **Edges**: the edges are drawn first as `<line>` elements with an arrowhead marker, so the nodes draw on top of the edges.
- **Labels**: the TransferIn and FailureMode nodes carry a text label below the symbol; the item node carries the RPN as a text annotation inside the box. The label style is sans-serif, size 10, centered (`text-anchor: middle`).
- **Legend**: the legend is a table at the bottom of the document with the columns Symbol, Kind, and Provenance. Each symbol is shown as a 32x32 miniature. The Provenance column reads "OMG RAAML notation geometry" for a kind that carries an OMG icon and "raaml convention (no OMG icon in the specification)" for a raaml convention.
- **No JavaScript**: the HTML document has no JavaScript. It renders offline and in any browser.
- **No external assets**: the HTML document has no external CSS or JavaScript files. All styles are inline or in the `<style>` block in the `<head>`.

### Mermaid Output

The Mermaid output is Mermaid flowchart code only:

- **Structure**: the output is a Mermaid flowchart with `graph TD` (top-down) for FTA and `graph LR` (left-to-right) for FMEA, preceded by comment lines carrying the analysis name and source file.
- **Symbol mapping**: standard Mermaid shapes cannot express the house pentagon, the curved gate bodies of AND, OR, XOR, SEQ, and MAJORITY_VOTE, the bowtie NOT, or the flat ellipse of the conditional event. The Mermaid emitter maps each kind to the closest standard Mermaid flowchart shape. The mapping is an approximation; the exact symbol geometry is carried by the HTML output.
  - circle `((label))`: BasicEvent, TransferIn, TransferOut
  - stadium `([label])`: ConditionalEvent (closest to the flat ellipse)
  - rhombus `{label}`: DormantEvent, UndevelopedEvent, FailureMode
  - hexagon `{{label}}`: HouseEvent, ZeroEvent (closest to the house pentagon)
  - rectangle `[label]`: TopEvent, IntermediateEvent, Item, AND, OR, XOR, SEQ, INHIBIT, MAJORITY_VOTE
  - asymmetric `]>label]`: NOT (closest to the bowtie)
  - rounded `(label)`: Cause, Effect
- **Exact symbol fidelity**: the exact symbol fidelity is carried by the HTML output. The Mermaid output is a simplified representation for Markdown renderers that support Mermaid.
- **No mermaid.js**: the package does not bundle mermaid.js. The Mermaid output is code only; the user's Markdown renderer must support Mermaid to render the diagram.

### Markdown Output

The Markdown output is a self-contained Markdown document:

- **Structure**: the document has a heading with the analysis name, a description paragraph, a Mermaid code block, a legend table, and the analysis identification.
- **Mermaid block**: the Mermaid code block is fenced with ```mermaid and contains the Mermaid flowchart code from the Mermaid output format.
- **Legend table**: the legend table lists each kind used in the diagram with its Provenance. Markdown cannot embed the SVG symbols, so the table has the columns Kind and Provenance (no symbol column).
- **Analysis identification**: the analysis identification is a definition list at the bottom, with the analysis name, description, and source file.
- **No external files**: the Markdown document is self-contained. It does not reference external SVG files or images.

## Legend and Identification

Every rendered diagram carries the symbol legend and the analysis identification:

### Symbol Legend

The legend lists only the symbols used in the diagram.

- **HTML**: a table with the columns Symbol, Kind, and Provenance. Each symbol is shown as a 32x32 miniature of the symbol geometry.
- **Markdown**: a table with the columns Kind and Provenance (no symbol column, since Markdown cannot embed the SVG).

The Provenance column reads "OMG RAAML notation geometry" for a kind that carries an OMG stereotype icon and "raaml convention (no OMG icon in the specification)" for a kind whose symbol is a raaml convention (TopEvent, IntermediateEvent, TransferOut, and the FMEA elements).

### Analysis Identification

The analysis identification is rendered as:

- **HTML**: the analysis name in an `<h1>`, the description in a `<p>` paragraph, and the source file in an `.analysis-info` block.
- **Mermaid**: comment lines at the top of the Mermaid code with the analysis name (`%% name`) and source file (`%% Source: file`).
- **Markdown**: a definition list at the bottom with the analysis name, description, and source file.

The source file is the path to the YAML analysis file that was rendered.

---

## Example

An example of a rendered FTA diagram is in `examples/` (a later task). The example shows the HTML, Mermaid, and Markdown outputs for a small fault tree with basic events, an OR gate, and a top event.