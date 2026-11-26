# Build ledger

What existed before the hackathon window (Nov 26, 08:00 IST), what was written
during it, and where AI tools were used.

## Before Nov 26 (learning and research only, no code reused)

Before the event the team explored self-hosted Flagsmith 2.294.0 in a throwaway
spike that is **not part of this repository** and was not copied into it. The
spike was mostly about a different idea that was dropped. Things learned there
that shaped this project:

- Experimentation on self-hosted needs `warehouse_type: postgres` with
  `config: {"source": "flagsmith_database"}`.
- In a scripted test, the Python SDK with `max_buffer_items=1` dropped 113 of
  270 exposures with no error. The canary includes this as the `tiny_buffer` fault
  and re-measures it here.
- In a scripted rollout experiment with a deliberately broken split, Flagsmith
  returned `srm_p_value: null`. This repository re-checks that during the event
  (see `results/`). Flagsmith's draft PR
  [#8798](https://github.com/Flagsmith/flagsmith/pull/8798) works on the
  sample-ratio check for rollout experiments; credit for finding and fixing it
  upstream belongs there.
- On 2.294.0, Pause does not stop serving, and a rollout cannot be changed after
  End. `canary ship` follows Pause, set 100%, verify, End for that reason.

Numbers from the spike are never used as results. Every result in `results/`
was produced during the event by the code in this repository.

## During the event

All code, configuration and documents in this repository were written from
Nov 26, 2026 onwards. The commit history shows the order.

## AI use

The team used Claude Code (Anthropic) as a coding assistant. Both team members
reviewed the code and can explain every part of it, as the rules require.
