# Diagram Notation Reference

## Purpose

Define the diagram notation for rendering FTA and FMEA analyses as HTML, Mermaid, and Markdown. The notation specifies the symbol for each event kind, gate kind, transfer node, and FMEA element, the layout rules for the FTA tree and the FMEA chain, and the embedding rules for each output format. The symbol library in `src/raaml/symbols/` implements this notation with original SVG designs that reproduce the documented geometry of the OMG RAAML specification stereotype icons. The representation decisions are in [ADR-21](../DECISIONS.md) (renderer approach), [ADR-22](../DECISIONS.md) (symbol provenance and licensing), and [ADR-23](../DECISIONS.md) (layered HTML+SVG stage, subtree-aligned orthogonal layouts, and exact symbol anchors).

## Structure

The document has the symbol geometry, the FTA event symbols, the FTA gate symbols, the transfer node symbols, the FMEA element symbols, the FTA tree layout, the FMEA chain layout, the output format rules, and the legend and identification requirements.

## Formatting Rules

- The symbol geometry follows the OMG RAAML specification conventions: 96x96 canvas, stroke `#000000`, width 3.
- The geometry of every OMG-backed symbol is verified against the decoded OMG stereotype icon (shape, coordinates, stroke, canvas), not reproduced from a prose description. The verification is productized as the symbol conformance check `scripts/check-symbols.py`.
- Symbols for kinds that carry no OMG stereotype icon use documented raaml conventions and are marked as raaml conventions in the legend.
- The layout is deterministic: identical input produces byte-identical output.
- The renderer validates every analysis file with the instance validator (ADR-17) before rendering.

---

## Symbol Geometry

All symbols in `src/raaml/symbols/` use the 96x96 canvas dimensions and the stroke conventions of the OMG RAAML specification:

- **Canvas**: 96x96 pixels (viewBox `0 0 96 96`)
- **Stroke color**: `#000000`
- **Stroke width**: 3
- **Fill**: none (transparent) unless the symbol design requires a fill
- **Text**: the symbol files themselves carry no text. In HTML output, text boxes and metadata badges are rendered in an overlaid HTML `<div>` layer managed by the renderer (ADR-23), giving native multi-line word wrapping without modifying the pure-geometry SVG symbol files.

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

**OMG icon status**: the 14 OMG stereotype icons are embedded as hex-encoded SVG content in the fetched XMI files. The symbol library implements original designs that reproduce the verified geometry. The symbol conformance check (`scripts/check-symbols.py`) verifies the geometry alignment at runtime when the reference files are present, and skips with a note when they are not.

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

**Transfer node labels**: Transfer nodes are labeled with the target file reference (for `TransferIn`) or the tree name (for `TransferOut`, rendered beside the `TopEvent` when `tree.transferOut` is `true`). The label is rendered in an HTML box below the triangle with full reserved canvas height.

## FMEA Element Symbols

The FMEA format is a tabular method in RAAML and has no graphical notation in the metamodel; the OMG specification carries no FMEA stereotype icons. The four FMEA symbols are therefore raaml conventions for the left-to-right cause-item-effect chain layout, and they follow the same 96x96 canvas and stroke conventions as the FTA symbols.

| FMEA element | Symbol file | OMG icon | Symbol geometry | Notes |
|---|---|---|---|---|
| `Item` | `fmea/item.svg` | No icon in specification | Rectangle 72x48 at (12,24), raaml convention | The item is the component or function under analysis; the rectangle marks it as the central node |
| `FailureMode` | `fmea/failure-mode.svg` | No icon in specification | Diamond (48,21)(75,48)(48,75)(21,48), raaml convention | The failure mode is the way the item fails; the diamond marks it as a state node |
| `Cause` | `fmea/cause.svg` | No icon in specification | Rounded rectangle 72x48 at (12,24), corner radius 10, raaml convention | The cause is a preceding event or condition; the rounded rectangle matches the top event style |
| `Effect` | `fmea/effect.svg` | No icon in specification | Rounded rectangle 72x48 at (12,24), corner radius 10, raaml convention | The effect is a following consequence; the rounded rectangle matches the cause style |
| `RPN` | (no symbol) | No icon in specification | No symbol; rendered as a badge inside the item card | The RPN (Risk Priority Number) is recorded as a badge inside the item node, not as a separate symbol |

**Failure-mode kinds are labels, not shapes**: the seven function failure kinds of `FMEALib.xmi` (`LossOfFunction`, `PartialFunction`, `IntermittentFunction`, `DelayedFunction`, `ExceedingFunction`, `DegradationOfFunction`, `UnintendedFunction`) share the single `fmea/failure-mode.svg` diamond. FMEA has no OMG notation that distinguishes the kinds graphically, so raaml renders one diamond icon and prints the kind verbatim inside the failure-mode card. Inventing seven distinct shapes would fabricate a notation that no standard backs.

**FMEA annotations**: every FMEA card carries its element name, wrapped description, and quantitative ratings when recorded: `Item` carries `item.id`, `rpn.RPN`, and `rpn.previousRPNValues`; `FailureMode` carries `kind`, `detectability`, and `premitigationDetectabilities`; `Cause` carries `occurrence` and `premitigationOccurrences`; `Effect` carries `severity` and `premitigationSeverities`.

## FTA Tree Layout

The FTA tree layout is a deterministic top-down subtree-aligned tree with orthogonal Manhattan bus routing (ADR-23).

1. **Root**: the `TopEvent` is placed at the top of the tree. When `tree.transferOut` is `true`, a `TransferOut` dashed triangle is placed to the right of the `TopEvent` and connected to its right edge by a horizontal dashed stem.
2. **Event and gate composition**:
   - `TopEvent` and `IntermediateEvent` render as sized rectangular frames (rounded for `TopEvent`, plain for `IntermediateEvent`) with their name, wrapped description, and optional probability/priority badges inside.
   - Non-rectangular event kinds (`BasicEvent`, `ConditionalEvent`, `DormantEvent`, `HouseEvent`, `UndevelopedEvent`, `ZeroEvent`) follow the IEC 61025 composite layout: a rectangular text box above (name, wrapped description, optional priority) connected by a short vertical stem to the inline 1:1 OMG SVG symbol below. Compact probability or `HouseEventProbability` status is placed inside the symbol's safe inner box for open-interior shapes (`BasicEvent`, `ConditionalEvent`, `HouseEvent`) or carried as a badge in the upper description box so internal strokes stay clear (`DormantEvent`, `UndevelopedEvent`, `ZeroEvent`).
   - Gates render their 1:1 inline OMG SVG symbol with a right-aligned HTML label (gate name and `m ≥ k` for `MAJORITY_VOTE`) placed in reserved space to the left of the gate body so it never collides with edges or `INHIBIT` condition branches.
3. **Subtree alignment and sibling order**: sibling nodes follow the document order of `gates`, `inputs`, and `condition`. Each subtree's horizontal span is computed bottom-up so every gate sits centered beneath its output event and sibling subtrees never overlap. Shared events in a DAG keep their first-visited primary placement and receive routed edges from additional consumer gates.
4. **INHIBIT condition branches**: `INHIBIT` gate `condition` events branch horizontally off the gate's right-hand condition stub `(95.856, 48)` into dedicated horizontal space reserved to the right of the gate's vertical input subtree, so condition nodes and input subtrees never collide.
5. **Orthogonal bus edges and exact anchors**: causality points from cause to effect (from lower inputs up to the gate, from `INHIBIT` conditions left into the gate's condition stub, and from the gate up to its output event). Orthogonal `<path>` bus connectors meet the exact geometric ports of each symbol (`x=43.856` for `INHIBIT` vertical stubs, bridged bottom stubs at `x=28, 68` for `AND`/`OR`/`XOR`/`SEQ`, exact box borders for rectangular events).
6. **Transfer nodes**: `TransferIn` nodes render as their triangle symbol with the target file reference wrapped below. The renderer does not chase references into other files; each file is rendered independently.
7. **Canvas size**: the canvas width and height enclose every node box, symbol, label, and connector with explicit outer padding so nothing is clipped.

**Determinism**: the layout is deterministic. Identical input produces byte-identical output. No random seeds, no time-dependent identifiers, and no hash-order iteration are used.

## FMEA Chain Layout

The FMEA chain layout is a deterministic three-column left-to-right chain (ADR-23).

1. **Chain order**: `Causes` are stacked vertically in the left column (document order, top to bottom), the `Item` card sits in the center column with the `FailureMode` card directly below it, and `Effects` are stacked vertically in the right column (document order, top to bottom).
2. **Dynamic card sizing**: every card's height is computed deterministically from its wrapped title, description, and rating badges with a safety margin, so text never overflows or clips. Each card embeds the inline SVG symbol of its kind (`fmea/cause.svg`, `fmea/item.svg`, `fmea/failure-mode.svg`, `fmea/effect.svg`).
3. **Vertical alignment**: the causes column, the center item-plus-failure-mode stack, and the effects column are each centered vertically within the canvas height.
4. **Edges**: orthogonal stepped SVG `<path>` edges with arrowheads point from cause to effect: from the right border of each cause card to the left border of the item card, from the right border of the item card to the left border of each effect card, and vertically from the bottom center of the item card to the top center of the failure-mode card.
5. **Canvas size**: the canvas width covers the three columns, inter-column gaps, and outer padding; the canvas height covers the tallest column plus outer padding, so the failure-mode card and all labels always fit inside the canvas.

**Determinism**: the layout is deterministic. Identical input produces byte-identical output. No random seeds, no time-dependent identifiers, and no hash-order iteration are used.

## Output Format Rules

The renderer emits three self-contained output formats: HTML, Mermaid, and Markdown. Each format has specific rules for embedding the symbols and the layout.

### HTML Output

The HTML output is a standalone HTML document using a layered HTML+SVG stage (ADR-23):

- **Structure**: the document has a `<head>` section with the escaped analysis name as `<title>` and an inline `<style>` block, and a `<body>` section with the analysis name as `<h1>`, an optional description `<p>`, the diagram stage, the symbol legend, and the `.analysis-info` identification block.
- **Layered stage**: `<div class='diagram-stage'>` (`position: relative`) holds a bottom `<svg class='diagram-svg'>` layer (orthogonal connector paths, arrowheads, shape frames, and inline 96x96-viewBox SVG symbols from `src/raaml/symbols/`) and a top `<div class='diagram-labels'>` layer containing absolutely positioned HTML `<div>` text boxes and rating/probability badges.
- **Escaping**: every dynamic string (`name`, `description`, labels, annotations, `source_file`) is escaped with `html.escape(..., quote=True)`.
- **Legend**: a table with the columns Symbol, Kind, and Provenance. Each symbol is shown as a 32x32 inline SVG miniature. The Provenance column reads "OMG RAAML notation geometry" for a kind that carries an OMG icon and "raaml convention (no OMG icon in the specification)" for a raaml convention.
- **No JavaScript and no external assets**: the HTML document has no JavaScript and no external CSS or image files. It renders offline in any browser.

### Mermaid Output

The Mermaid output is Mermaid flowchart code only:

- **Structure**: a Mermaid flowchart with `graph TD` (top-down) for FTA and `graph LR` (left-to-right) for FMEA, preceded by comment lines carrying the analysis name and source file.
- **Quoted labels**: every node label is double-quoted and escaped (`"` replaced with `#quot;`, newlines collapsed to spaces) so punctuation in descriptions never breaks Mermaid syntax.
- **Symbol mapping**: standard Mermaid shapes cannot express the house pentagon, the curved gate bodies of AND, OR, XOR, SEQ, and MAJORITY_VOTE, the bowtie NOT, or the flat ellipse of the conditional event. The Mermaid emitter maps each kind to the closest valid standard Mermaid flowchart shape; exact symbol fidelity is carried by the HTML output:
  - circle `(("label"))`: BasicEvent, TransferIn, TransferOut
  - stadium `(["label"])`: ConditionalEvent (closest to the flat ellipse)
  - rhombus `{"label"}`: DormantEvent, UndevelopedEvent, FailureMode
  - hexagon `{{"label"}}`: HouseEvent, ZeroEvent (closest to the house pentagon)
  - rectangle `["label"]`: TopEvent, IntermediateEvent, Item, AND, OR, XOR, SEQ, INHIBIT, MAJORITY_VOTE
  - asymmetric `>"label"]`: NOT (closest to the bowtie)
  - rounded `("label")`: Cause, Effect
- **Edges**: causal edges use `-->`; `INHIBIT` condition edges use `-. condition .->`; `TransferOut` links use `-.->`.
- **No mermaid.js**: the package does not bundle mermaid.js.

### Markdown Output

The Markdown output is a self-contained Markdown document:

- **Structure**: the document has a heading with the analysis name, an optional description paragraph, a fenced ```mermaid code block, a legend table, and the analysis identification section.
- **Legend table**: lists each kind used in the diagram with its Provenance (`Kind` and `Provenance` columns).
- **Analysis identification**: bold-label paragraphs (`**Name:**`, optional `**Description:**`, and `**Source:**`) at the bottom of the document.
- **No external files**: the Markdown document is self-contained and references no external SVG files or images.

## Legend and Identification

Every rendered diagram carries the symbol legend and the analysis identification:

### Symbol Legend

The legend lists only the symbols used in the diagram.

- **HTML**: a table with the columns Symbol, Kind, and Provenance. Each symbol is shown as a 32x32 miniature of the symbol geometry.
- **Markdown**: a table with the columns Kind and Provenance (no symbol column, since Markdown cannot embed the SVG).

The Provenance column reads "OMG RAAML notation geometry" for a kind that carries an OMG stereotype icon and "raaml convention (no OMG icon in the specification)" for a kind whose symbol is a raaml convention (TopEvent, IntermediateEvent, TransferOut, and the FMEA elements).

### Analysis Identification

The analysis identification is rendered as:

- **HTML**: the analysis name in an `<h1>`, the optional description in a `<p>`, and the full identification (name, description, source file) in an `.analysis-info` block.
- **Mermaid**: comment lines at the top of the Mermaid code with the analysis name (`%% name`) and source file (`%% Source: file`).
- **Markdown**: bold-label paragraphs at the bottom with the analysis name, optional description, and source file.

The source file is the path to the YAML analysis file that was rendered.

---

## Example

The `examples/` directory holds rendered HTML diagrams (`examples/ledger-sync-fta.html` and `examples/ledger-sync-fmea.html`) for the `ledger-sync` example analyses. The golden snapshot corpus in `tests/golden/diagram/` holds HTML, Mermaid, and Markdown outputs for the golden and example analyses.
