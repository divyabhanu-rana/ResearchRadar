# Demo plan

## Current mock frontend

1. Open the static UI and point out the persistent **MOCK MODE · Illustrative data** label.
2. Show the Overview topic, sample counts, paper preview, and activity.
3. Start the local Monitor simulation; explain that it creates browser-only events and does not contact sources or control a backend agent.
4. Search, filter, and sort the sample Library records, then inspect a paper detail and mock evidence.
5. Open a sample briefing, review the illustrative findings and citation layout, and use the print view.
6. Show the Safety screen's explicit statement that backend enforcement is disconnected.
7. Edit Settings, save the browser-local preview, and refresh to see that local mock preferences persist.

All records and events in this demo are illustrative. No research was retrieved, verified, or processed by an agent. Do not present sample claims as research findings.

## Backend integration demo (future)

After the team agrees on and implements the API contract, demonstrate a real configuration, backend-confirmed run, observed events, retrieved paper and evidence, generated briefing with citations, and backend-reported safety/audit state. Clearly identify unavailable or simulated steps.

## Reliability checklist

- Keep a deterministic local fallback and label it.
- Confirm the app starts with the documented command.
- Verify the live/mock indicator follows actual API mode and errors.
- Avoid depending on fragile external sources during a presentation.
