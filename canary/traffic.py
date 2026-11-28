"""Known-identity A/A traffic.

The application side is plain SDK usage: `get_experiment_flag` for every
identity, then `track_event` for those who convert. Both arms convert at the
same rate because this is an A/A test, so any difference Flagsmith reports is
noise or a broken pipeline.

The ledger records what the application sent. A fault, if any, filters events
inside the SDK's event processor, after the application has handed them over,
the way a real pipeline loses data.
"""
import json
import random
import time
from collections import Counter

from flagsmith import EventProcessorConfig, Flagsmith

from .faults import Fault


class _LossyProcessor:
    """Wraps the SDK event processor and drops events according to a fault plan.

    The exposure event carries the variant the SDK just served, so the filter
    knows the arm without any extra API call."""

    def __init__(self, inner, plan):
        self._inner = inner
        self._plan = plan

    def track_exposure_event(self, feature_name, identifier=None, value=None, **kwargs):
        if self._plan.deliver(identifier, "exposure", None if value is None else str(value)):
            self._inner.track_exposure_event(feature_name=feature_name, identifier=identifier, value=value, **kwargs)

    def track_event(self, event, identifier=None, **kwargs):
        if self._plan.deliver(identifier, "conversion", self._plan.arm.get(identifier)):
            self._inner.track_event(event=event, identifier=identifier, **kwargs)

    def __getattr__(self, name):
        return getattr(self._inner, name)


class _Plan:
    """Per-identity random draws, made in a fixed order, and the rules that turn them into losses."""

    def __init__(self, fault, rate_for):
        self.fault, self.rate_for = fault, rate_for
        self.draws, self.arm = {}, {}
        # Ground truth for evaluation only: events the fault actually removed, by kind and arm.
        self.dropped = {"exposures": Counter(), "conversions": Counter()}

    def converts(self, identifier, arm):
        return self.draws[identifier]["conversion_0"] < self.rate_for(arm)

    def deliver(self, identifier, kind, arm):
        delivered = self._deliver(identifier, kind, arm)
        if not delivered:
            self.dropped["exposures" if kind == "exposure" else "conversions"][arm] += 1
        return delivered

    def _deliver(self, identifier, kind, arm):
        draw = self.draws.get(identifier)
        if draw is None or arm is None:
            return True
        if draw["pipeline_down"]:
            return False
        if kind == "exposure":
            lost = draw["exposure"] < self.fault.exposure_loss_for(arm)
            if lost and self.fault.loss_only_nonconverters and self.converts(identifier, arm):
                lost = False
            return not lost
        return not draw["conversion"] < self.fault.conversion_loss_for(arm)


def run_traffic(env_key, api_url, events_url, flag, event, window_id, n, conversion_rate, fault: Fault,
                seed, ledger_path=None, log=print):
    """Send one window of traffic. Returns the sent summary; writes the ledger if a path is given."""
    rng = random.Random(seed)
    sdk = Flagsmith(environment_key=env_key, api_url=api_url, enable_events=True,
                    event_processor_config=EventProcessorConfig(events_api_url=events_url,
                                                                max_buffer_items=fault.buffer_items))
    # A/A traffic uses one rate. A per-arm dict is only for demo experiments with a real difference.
    per_arm = isinstance(conversion_rate, dict)

    def rate_for(arm):
        return conversion_rate.get(arm, 0.0) if per_arm else conversion_rate

    plan = _Plan(fault, rate_for)
    if fault.exposure_loss or fault.conversion_loss or fault.stop_after < 1.0:
        sdk._event_processor = _LossyProcessor(sdk._event_processor, plan)
    conversion_event = event + fault.event_suffix

    rows = []
    started = time.time()
    for i in range(n):
        identity = f"aa-{window_id}-{i:05d}"
        # Every random draw happens in the same order whatever the fault, so the
        # same seed gives the same people and conversions with or without a fault.
        conversion_0 = rng.random()
        exposure_draw, conversion_draw = rng.random(), rng.random()
        plan.draws[identity] = {"conversion_0": conversion_0, "exposure": exposure_draw,
                                "conversion": conversion_draw, "pipeline_down": i >= fault.stop_after * n}

        served = sdk.get_experiment_flag(flag, identifier=identity)
        arm = str(served.variant or served.value)
        plan.arm[identity] = arm
        converts = plan.converts(identity, arm)
        if converts:
            sdk.track_event(conversion_event, identifier=identity)
        rows.append({"identity": identity, "arm": arm, "exposure_sent": True, "converted": converts,
                     "in_experiment": bool(served.experiment and served.experiment.in_experiment)})
        if (i + 1) % 100 == 0:
            log(f"  sent {i + 1}/{n} identities ({time.time() - started:.0f}s)")

    sdk.flush_events()
    dropped_by_sdk = getattr(getattr(sdk, "_event_processor", None), "_dropped_count", None)
    sdk.close() if hasattr(sdk, "close") else None

    exposures = Counter(r["arm"] for r in rows if r["in_experiment"])
    conversions = Counter(r["arm"] for r in rows if r["in_experiment"] and r["converted"])
    if ledger_path:
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        with ledger_path.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row) + "\n")
    return {
        "identities": n,
        "exposures": dict(exposures),
        "conversions": dict(conversions),
        "not_in_experiment": sum(1 for r in rows if not r["in_experiment"]),
        "sdk_dropped_events": dropped_by_sdk,
        "fault_dropped": {kind: dict(arms) for kind, arms in plan.dropped.items()},
        "seconds": round(time.time() - started, 1),
    }
