# Tracevilo design system

[Brand guidelines](BRAND.md) define the split T, typography, palette and voice. The application uses Lucide for its primary interface icons and local Geist variable fonts.

## Foundations

Use the name, description and symbol paths in `frontend/src/brand.ts`. The theme and spacing tokens live in `frontend/src/design.css`, with console component layouts in `style.css` and the public preview in `marketing.css`. Static browser assets live under `frontend/public`. Keep the document head, manifest and FastAPI title aligned with the name.

Start in dark mode. Preserve explicit device preferences and the signed-in profile setting. Use the same workspace-specific theme keys across upgrades. Use success green, failure red, warning amber and reused cyan alongside readable labels. The guest preview never sends telemetry. The interactive demo creates an isolated simulation.

## Workspace conventions

- **Understand** covers Overview, Agents and Analytics. Start with exceptions, throughput and reliability in the selected environment.
- **Execute** covers Workflows and Agent Network. The canvas follows active runs. Showcase defaults to the latest attempt and allows explicit history selection. Key each run, canvas, comparison and history independently.
- **Investigate** covers Traces, Incidents and Execution Replay. Preserve individual incident records inside groups. Separate recorded errors from inferred causes. Scrubbing reconstructs the state at the playhead.
- **Recover** compares the restart path with the actual retry. Cyan links lead to source traces. A reference path describes required steps. Only a matching, prior complete run supplies measured baseline values. Keep execution outcome, output completeness and benchmark eligibility separate.
- **Assist** uses workflow context and references. **Configure** holds Settings and Integrations.

Use Tab and Shift+Tab to move through controls. Enter or Space activates buttons. Command/Ctrl+K opens search. Preserve visible focus, reduced-motion rules and non-drag alternatives to canvas navigation. Animation conveys active work. A terminal workflow must stop packets and recovery indicators. The landing illustration is explicitly an example and never contributes to telemetry.

## Presentation and investigation

Showcase scopes its dark palette to the presentation shell. It leaves the workspace preference unchanged. The stage track follows recorded spans and reuse references. Cyan indicates a persisted source, green a successful execution, red a failure and hatching a blocked downstream dependency. The right pane follows the active agent until a node is selected. Choose Follow execution to resume automatic selection.

The landing demonstration illustrates a failure and selective retry using the same six roles. Only the workspace displays recorded metrics. The Overview chart divides the selected window into twelve equal intervals. The small trend lines require at least three nonzero buckets. Use arrow keys on the chart for interval values. A dash denotes unavailable measurements. Unknown marks missing evidence and zero denotes a measured or derived count of none.
