# Notes on self-hosted Flagsmith 2.294.0

Observations made with this repository during the event. Each one points to
the file that shows it. All traffic is synthetic and labelled.

## 1. `srm_p_value` is null on rollout-based experiments

Every canary window and both Demo Shop runs returned `"srm_p_value": null` from
the results API, including the Demo Shop run where 524 treatment exposures were
sent and only 374 were counted (`results/demo/`). Our own chi-square against
the declared 50/50 split gave p = 0.00047 for that run.

Flagsmith's draft PR [#8798](https://github.com/Flagsmith/flagsmith/pull/8798)
works on the sample-ratio check for rollout experiments. aa-canary does not
depend on it: it reads the split each experiment declares and computes its own,
using the threshold the
[statistics docs](https://docs.flagsmith.com/experimentation/statistics)
describe (one-in-a-thousand, from 100 identities).

## 2. A broken pipeline produces a confident fake winner

In the Demo Shop runs, both arms converted at the same true rate (10%)
(`results/demo/`):

- A fault dropped 30% of treatment exposures from people who did not convert.
  Flagsmith reported a 97.0% chance that treatment wins.
- A fault dropped 30% of control's conversion events. Flagsmith reported a
  **99.3%** chance that treatment wins. The split stayed healthy (972/1028,
  p = 0.21) and both arms had plenty of conversions (71/116), so nothing in the
  experiment's own numbers looks wrong. Only comparing against what was sent
  (94 control conversions sent, 71 counted) reveals it.

## 3. The Python SDK can lose events silently

With `EventProcessorConfig(max_buffer_items=1)` and 400 identities sent quickly,
Flagsmith counted 294 of 400 exposures and 0 of 74 conversions. The SDK raised
no error (`results/dev-sweep-1/`, fault `tiny_buffer`). With the default
buffer (1000) and `flush_events()`, every window reconciled exactly.

This matters because the
[Run an experiment](https://docs.flagsmith.com/experimentation/run-an-experiment)
troubleshooting page suggests `max_buffer_items=1` for short Python scripts, so
that events aren't left in the buffer at exit. The
[coding-agent setup prompt](https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent)
gives the same advice and doesn't mention `flush_events()`. In our test, that setting lost
more data under rapid traffic than it saved. Calling `flush_events()` before
exit kept everything. We haven't tested slow traffic, where the setting may be
harmless.

## 4. A ratio test cannot see symmetric loss

With 25% of exposures lost in both arms, counted arms were 163/149 against
205/195 sent. The sample ratio still looks normal; only sent-versus-counted
reconciliation catches it (`results/dev-sweep-1/`, fault `symmetric_loss`).

## Operational details used by the code

- Experimentation on self-hosted needs a warehouse connection; we use
  `{"warehouse_type": "postgres", "config": {"source": "flagsmith_database"}}`.
- Results are recomputed on request (`exposures/refresh/`, `results/refresh/`).
  The canary waits 5 minutes between refreshes of the same experiment.
- `canary ship` uses this order: Pause, set the winner to 100%, check new
  identities, End. On this version, Pause does not stop serving (60 new
  identities split 33/27 while paused), and changing the rollout after End
  returns HTTP 400 "Cannot change the rollout of a completed experiment."
  (`results/flagsmith-checks/rollout-order.json`, `scripts/check_rollout_order.py`).
