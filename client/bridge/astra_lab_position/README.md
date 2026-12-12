# Astra lab position, read-only

Install as `mods/astra_lab_position` in the isolated Astra QA client only. Generate `lab_port.lua` with `ASTRA_LAB_BOT_API_PORT` from `services.bot_api` in the repo's `ports.json`. This module posts coordinates, character/client/world identity, health/mana/soul/level/free capacity and up to 64 visible same-floor creatures; the API accepts only `TestQA`, client `860`, and `127.0.0.1:7171` (optionally with the `:860` suffix). The API expires the last sample after ten seconds without a pulse.

This module is read-only telemetry: it does not move, talk, log in or interact. The endpoint binds to loopback; the identity check is a lab-scope guard, not authentication for a public service. Telemetry remains separate from the simulated engine and the React panel only displays the latest sample.

`LiveAdapter` is a separate game-control interface. It is not the React panel adapter. Its initial scope is one adjacent same-floor movement with an Astra position receipt plus stop; NPC interaction, combat and healing remain unsupported. The new stats/creature feed gives the engine real survival and encounter observations, but does not authorize those actions by itself.

Acceptance: in the separate lab client log in manually, verify real coordinates in the React telemetry card, walk three steps, change floor, remain still for more than ten seconds (must stay active), then log out (must become stale). The demo grid must never display this as simulated movement.
