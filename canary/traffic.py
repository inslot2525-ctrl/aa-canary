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
    """Wraps the SDK event processor and drops events according to a fault plan."""

    def __init__(self, inner, plan):
        self._inner = inner
        self._plan = plan

    def track_exposure_event(self, feature_name, identifier=None, **kwargs):
        if self._plan.deliver(identifier, "exposure"):
            self._inner.track_exposure_event(feature_name=feature_name, identifier=identifier, **kwargs)

    def track_event(self, event, identifier=None, **kwargs):
        if self._plan.deliver(identifier, "conversion"):
            self._inner.track_event(event=event, identifier=identifier, **kwargs)

    def __getattr__(self, name):
        return getattr(self._inner, name)


class _Plan:
    def __init__(self):
        self.drop = set()

    def deliver(self, identifier, kind):
        return (identifier, kind) not in self.drop


def run_traffic(env_key, api_url, events_url, flag, event, window_id, n, conversion_rate, fault: Fault,
                seed, ledger_path=None, log=print):
    """Send one window of A/A traffic. Returns the sent summary and the ledger rows."""
    rng = random.Random(seed)
    sdk = Flagsmith(environment_key=env_key, api_url=api_url, enable_events=True,
                    event_processor_config=EventProcessorConfig(events_api_url=events_url,
                                                                max_buffer_items=fault.buffer_items))
    plan = _Plan()
    if fault.exposure_loss or fault.conversion_loss or fault.stop_after < 1.0:
        sdk._event_processor = _LossyProcessor(sdk._event_processor, plan)
    conversion_event = event + fault.event_suffix
    # A/A traffic uses one rate. A per-arm dict is only for demo experiments with a real difference.
    per_arm = isinstance(conversion_rate, dict)

    def rate_for(arm):
        return conversion_rate.get(arm, 0.0) if per_arm else conversion_rate

    rows = []
    started = time.time()
    for i in range(n):
        identity = f"aa-{window_id}-{i:05d}"
        # Every random draw happens in the same order whatever the fault, so the
        # same seed gives the same people and conversions with or without a fault.
        conversion_draw_0 = rng.random()
        exposure_draw, conversion_draw = rng.random(), rng.random()

        # Decide losses before the SDK call, using the arm the identity will get.
        pipeline_down = i >= fault.stop_after * n
        arm_preview = None
        if fault.exposure_loss or fault.conversion_loss or per_arm:
            preview = sdk.get_identity_flags(identity).get_flag(flag)
            arm_preview = str(preview.variant or preview.value)
        converts = conversion_draw_0 < rate_for(arm_preview)
        lose_exposure = pipeline_down or (
            arm_preview is not None and exposure_draw < fault.exposure_loss_for(arm_preview)
            and not (fault.loss_only_nonconverters and converts))
        lose_conversion = pipeline_down or (
            arm_preview is not None and conversion_draw < fault.conversion_loss_for(arm_preview))
        if lose_exposure:
            plan.drop.add((identity, "exposure"))
        if lose_conversion:
            plan.drop.add((identity, "conversion"))

        served = sdk.get_experiment_flag(flag, identifier=identity)
        arm = str(served.variant or served.value)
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
        "seconds": round(time.time() - started, 1),
    }
