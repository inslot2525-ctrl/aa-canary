"""Pipeline faults the canary can inject into its own A/A traffic.

Every fault sits between the application and Flagsmith: the application still
believes it served the flag and recorded the event, and writes that intent to
its ledger. Only what reaches Flagsmith changes. That is how real pipeline bugs
behave (ad blockers, dropped batches, renamed events, a collector going down).

`tiny_buffer` is not simulated at all: it uses the real Flagsmith Python SDK with
`max_buffer_items=1`, which drops buffered events in rapid traffic.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Fault:
    name: str
    description: str
    # Probability that an exposure is lost, by arm; applied to everyone or only non-converters.
    exposure_loss: tuple = ()
    loss_only_nonconverters: bool = False
    # Probability that a conversion event is lost, by arm.
    conversion_loss: tuple = ()
    # Send conversions under a different event name than the metric expects.
    event_suffix: str = ""
    # SDK event buffer size. Small values reproduce the SDK's own drop behaviour.
    buffer_items: int = 1000
    # After this fraction of identities, nothing more reaches Flagsmith.
    stop_after: float = 1.0

    def exposure_loss_for(self, arm):
        return dict(self.exposure_loss).get(arm, 0.0)

    def conversion_loss_for(self, arm):
        return dict(self.conversion_loss).get(arm, 0.0)


FAULTS = {f.name: f for f in [
    Fault("none", "Clean pipeline. Everything the app sends reaches Flagsmith."),
    Fault("skewed_loss", "20% of treatment exposures are lost (one-sided drop, e.g. a slow page in one arm).",
          exposure_loss=(("treatment", 0.20),)),
    Fault("nonconverter_loss", "30% of treatment exposures from people who do not convert are lost, "
          "so treatment looks better than it is.",
          exposure_loss=(("treatment", 0.30),), loss_only_nonconverters=True),
    Fault("symmetric_loss", "25% of exposures are lost in both arms. The ratio stays 50/50, "
          "so a sample-ratio test alone cannot see it.",
          exposure_loss=(("control", 0.25), ("treatment", 0.25))),
    Fault("conversion_loss", "30% of control conversion events are lost, so treatment looks better.",
          conversion_loss=(("control", 0.30),)),
    Fault("event_rename", "Conversions are sent under a renamed event, so the metric counts none.",
          event_suffix="_v2"),
    Fault("tiny_buffer", "The real SDK runs with max_buffer_items=1 and drops events under load.",
          buffer_items=1),
    Fault("stop_reporting", "Halfway through the window nothing more reaches Flagsmith "
          "(collector down).", stop_after=0.5),
]}


def get_fault(spec):
    """A catalogue name ("symmetric_loss") or a full spec dict, e.g.
    {"name": "h3", "exposure_loss": {"control": 0.1, "treatment": 0.1}}."""
    if isinstance(spec, Fault):
        return spec
    if isinstance(spec, dict):
        allowed = {"name", "description", "exposure_loss", "loss_only_nonconverters", "conversion_loss",
                   "event_suffix", "buffer_items", "stop_after"}
        unknown = set(spec) - allowed
        if unknown:
            raise SystemExit(f"unknown fault fields: {', '.join(sorted(unknown))}")
        fields = dict(spec)
        for key in ("exposure_loss", "conversion_loss"):
            if isinstance(fields.get(key), dict):
                fields[key] = tuple(sorted(fields[key].items()))
        fields.setdefault("name", "custom")
        fields.setdefault("description", "custom fault from a schedule")
        return Fault(**fields)
    try:
        return FAULTS[spec]
    except KeyError:
        raise SystemExit(f"unknown fault {spec!r}; choose from: {', '.join(FAULTS)}")
