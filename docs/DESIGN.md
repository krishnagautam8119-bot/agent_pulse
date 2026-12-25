# Tracevilo design system

[Brand guidelines](BRAND.md) define the route mark, typography, palette and voice. The application uses Lucide for its primary interface icons and locally served Instrument Serif, Hanken Grotesk and Geist Mono.

## Foundations

Use the name, description and symbol paths in `frontend/src/brand.ts`. The theme and spacing tokens live in `frontend/src/design.css`, with console component layouts in `style.css` and the public preview in `marketing.css`. Static browser assets live under `frontend/public`. Keep the document head, manifest and FastAPI title aligned with the name.

Default to light mode. Preserve explicit device preferences and the signed-in profile setting. Use the same workspace-specific theme keys across upgrades. Use success green, failure red, warning amber and steel blue reuse alongside readable labels. The guest preview never sends telemetry. The interactive demo creates an isolated simulation.

## Workspace conventions

- **Understand** covers Overview, Agents and Analytics. Start with exceptions, throughput and reliability in the selected environment.
- **Execute** covers Workflows and Agent Network. The canvas follows active runs. Showcase defaults to the latest attempt and allows explicit history selection. Key each run, canvas, comparison and history independently.
- **Investigate** covers Traces, Incidents and Execution Replay. Preserve individual incident records inside groups. Separate recorded errors from inferred causes. Scrubbing reconstructs the state at the playhead.
- **Recover** compares the restart path with the actual retry. Steel blue links lead to source traces. A reference path describes required steps. Only a matching, prior complete run supplies measured baseline values. Keep execution outcome, output completeness and benchmark eligibility separate.
- **Assist** uses workflow context and references. **Configure** holds Settings and Integrations.

Use Tab and Shift+Tab to move through controls. Enter or Space activates buttons. Command/Ctrl+K opens search. Preserve visible focus, reduced-motion rules and non-drag alternatives to canvas navigation. Animation conveys active work. A terminal workflow must stop packets and recovery indicators. The landing illustration is explicitly an example and never contributes to telemetry.

## Presentation and investigation

Showcase shares the workspace theme and provides its own accessible toggle. The stage track follows recorded spans and reuse references. Steel blue indicates a persisted source, green a successful execution, red a failure and hatching a blocked downstream dependency. The right pane follows the active agent until a node is selected. Choose Follow execution to resume automatic selection.

The landing demonstration illustrates a failure and selective retry using the same six roles. Only the workspace displays recorded metrics. The Overview chart divides the selected window into twelve equal intervals. The small trend lines require at least three nonzero buckets. Use arrow keys on the chart for interval values. A dash denotes unavailable measurements. Unknown marks missing evidence and zero denotes a measured or derived count of none.

## Page structure

Use a full-width header with an aligned inner rail. The desktop landing page uses a 45/55 split. Below 941 px the story reads top to bottom. Keep one primary decision per section. Use the small mono index to separate observation, diagnosis, recovery and analytics. The Python example uses the current origin. The application exposes the FastAPI schema at /docs. Provider links lead to the existing integration route.

The simulation draws six SVG modules from a single face, edge and base definition. Each module is a native button. The display pauses at a timeout until the visitor retries, restarts, or inspects a node. The three completed steps remain marked as reused. Pause the timer when the tab or section is hidden. Start at the failure under reduced motion and stop decorative movement. Static sample measurements below the diagram illustrate a release pipeline.

## Interface rules

Use 4, 8, 12, 16, 20 and 24 px increments. Keep corners near 4 px. Separate dashboard sections with rules and use elevation for transient controls. Primary actions use opposite-polarity ink and secondary actions use outlines. Reserve underlined links for navigation. Pair disabled styling with the native disabled state. Use a two-pixel focus ring with offset. Do not communicate status with colour alone.

Combine active agents, failure rate and P95 latency with current health. Keep the time filter near the page heading. A dashed failure series distinguishes the second line. Miniature trace bars show up to 18 measured spans, scaled to the longest measured duration in each result. Use the waterfall for absolute time and exact span details. In narrow layouts, retain the accompanying text and omit the miniature bars.

Buttons transition in about 160 ms. Drawers and popovers take about 220 ms, workspace pages 280 ms and the hero 500 ms. Use the reduced-motion media query to remove nonessential motion. Tab through node controls, use Enter or Space to inspect, and use Escape to dismiss dialogs. Use status regions for loading and alerts for recoverable errors.

## Local development

Use the project lockfile and run `npm --prefix frontend ci` followed by `npm --prefix frontend run build`. The browser assets under frontend/public include font licenses. To return to the preceding design with a clean tree, stop the preview, switch to `feature/tracevilo-redesign` at `9ce0561`, reinstall its dependencies and rebuild. The redesign has no schema migration.
