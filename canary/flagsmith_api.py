"""Thin Flagsmith Admin API client (standard library only) and the experiment
operations the canary needs."""
import json
import time
import urllib.error
import urllib.request

# Flagsmith rate-limits a manual results refresh to once per 5 minutes per experiment.
REFRESH_GAP_SECONDS = 305


class FlagsmithError(RuntimeError):
    def __init__(self, method, path, status, text):
        super().__init__(f"{method} {path} -> HTTP {status}: {text[:300]}")
        self.status = status
        self.text = text


class Admin:
    def __init__(self, api_url, api_key=None, token=None, timeout=60):
        self.api_url = api_url.rstrip("/")
        if api_key:
            self.auth = f"Api-Key {api_key}"
        elif token:
            self.auth = f"Token {token}"
        else:
            self.auth = None
        self.timeout = timeout

    def call(self, method, path, body=None, allow=()):
        data = None if body is None else json.dumps(body).encode()
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.auth:
            headers["Authorization"] = self.auth
        request = urllib.request.Request(f"{self.api_url}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                text = response.read().decode()
                return json.loads(text) if text else None
        except urllib.error.HTTPError as error:
            text = error.read().decode(errors="replace")
            if error.code in allow:
                return {"_status": error.code, "_text": text}
            raise FlagsmithError(method, path, error.code, text) from None

    get = lambda self, path, **kw: self.call("GET", path, **kw)  # noqa: E731
    post = lambda self, path, body=None, **kw: self.call("POST", path, body, **kw)  # noqa: E731
    patch = lambda self, path, body=None, **kw: self.call("PATCH", path, body, **kw)  # noqa: E731


# ---------------------------------------------------------------- experiments

def experiment_path(env_key, experiment_id):
    return f"/environments/{env_key}/experiments/{experiment_id}"


def rollout_body(option_id, treatment_share, control_value="control"):
    return {
        "enabled": True, "rollout_percentage": 100,
        "feature_state_value": {"type": "string", "value": control_value},
        "multivariate_feature_state_values": [
            {"multivariate_feature_option": option_id, "percentage_allocation": treatment_share}],
    }


def create_experiment(admin, project_id, env_key, flag_name, event_name, title, hypothesis,
                      treatment_share=50):
    """Create a multivariate flag (control/treatment), an occurrence metric and a running experiment."""
    feature = admin.post(f"/projects/{project_id}/features/", {
        "name": flag_name, "default_enabled": True, "initial_value": "control", "type": "MULTIVARIATE",
        "description": "Created by aa-canary.",
    })
    option = admin.post(f"/projects/{project_id}/features/{feature['id']}/mv-options/", {
        "feature": feature["id"], "type": "unicode", "string_value": "treatment",
        "key": "treatment", "default_percentage_allocation": 0,
    })
    metric = admin.post(f"/environments/{env_key}/experiment-metrics/", {
        "name": f"{event_name} ({flag_name})", "aggregation": "occurrence", "direction": "up",
        "definition": {"version": 1, "event": event_name},
    })
    experiment = admin.post(f"/environments/{env_key}/experiments/", {
        "feature": feature["id"], "name": title, "hypothesis": hypothesis,
        "metrics": [{"metric": metric["id"], "expected_direction": "increase"}],
        "experiment_rollout": rollout_body(option["id"], treatment_share),
    })
    admin.post(f"{experiment_path(env_key, experiment['id'])}/start/")
    return {"experiment_id": experiment["id"], "feature_id": feature["id"], "option_id": option["id"],
            "metric_id": metric["id"], "flag": flag_name, "event": event_name}


def get_experiment(admin, env_key, experiment_id):
    return admin.get(f"{experiment_path(env_key, experiment_id)}/")


def declared_split(experiment):
    """Read the split the experiment says it serves, from its rollout.

    Returns {"control": 50.0, "<option key or id>": 50.0}. The control share is
    whatever the multivariate allocations leave over.
    """
    rollout = experiment.get("experiment_rollout") or {}
    values = rollout.get("multivariate_feature_state_values") or []
    feature = experiment.get("feature") if isinstance(experiment.get("feature"), dict) else {}
    labels = {}
    for option in feature.get("multivariate_options") or []:
        value = next((option.get(k) for k in ("string_value", "integer_value", "boolean_value")
                      if option.get(k) is not None), option.get("id"))
        labels[option.get("id")] = str(value)
    split = {}
    for value in values:
        option = value.get("multivariate_feature_option")
        option_id = option.get("id") if isinstance(option, dict) else option
        key = labels.get(option_id, f"option-{option_id}")
        split[key] = split.get(key, 0.0) + float(value.get("percentage_allocation", 0))
    split["control"] = max(0.0, 100.0 - sum(split.values()))
    return split


def _results_counts(payload):
    """Per-arm identities and conversions from a results payload."""
    exposures, conversions, inference = {}, {}, {}
    for metric in (payload or {}).get("metrics", []) or []:
        for arm, stats in (metric.get("variants") or {}).items():
            if isinstance(stats, dict):
                exposures[arm] = max(exposures.get(arm, 0), int(stats.get("n", 0)))
                conversions[arm] = int(round(stats.get("sum", 0)))
        inference = metric.get("inference") or {}
    if not exposures:
        for point in ((payload or {}).get("exposures_timeseries") or {}).get("points", []) or []:
            for arm, count in (point.get("new_identities") or {}).items():
                exposures[arm] = exposures.get(arm, 0) + int(count)
    return exposures, conversions, inference


def refresh_results(admin, env_key, experiment_id, want_exposures=None, attempts=3, poll_seconds=150,
                    log=print):
    """Ask Flagsmith to recompute exposures and results, and wait for a fresh answer.

    Retries (respecting the 5-minute refresh limit) until the counted identities reach
    `want_exposures`, or attempts run out. A pipeline that loses data never reaches it,
    which is exactly what the canary is meant to notice, so the last read is returned.
    """
    path = experiment_path(env_key, experiment_id)
    results = None
    for attempt in range(1, attempts + 1):
        before = (admin.get(f"{path}/results/") or {}).get("results") or {}
        prior_as_of, prior_error = before.get("as_of"), before.get("last_error_at")
        admin.post(f"{path}/exposures/refresh/", allow=(429,))
        admin.post(f"{path}/results/refresh/", allow=(429,))
        requested = time.time()
        while time.time() - requested < poll_seconds:
            time.sleep(5)
            results = (admin.get(f"{path}/results/") or {}).get("results")
            if results and results.get("last_error_at") != prior_error:
                break
            if results and results.get("payload") is not None and results.get("as_of") != prior_as_of:
                break
        counted = sum(_results_counts((results or {}).get("payload"))[0].values())
        log(f"  results attempt {attempt}: {counted} identities counted"
            + (f" (sent {want_exposures})" if want_exposures is not None else ""))
        if want_exposures is None or counted >= want_exposures or attempt == attempts:
            return results
        wait = max(0, REFRESH_GAP_SECONDS - (time.time() - requested))
        log(f"  waiting {int(wait)}s for Flagsmith's refresh limit")
        time.sleep(wait)
    return results


def read_results(admin, env_key, experiment_id):
    return (admin.get(f"{experiment_path(env_key, experiment_id)}/results/") or {}).get("results")


def counts_from_results(results):
    return _results_counts((results or {}).get("payload"))


# ---------------------------------------------------------------- feature states

def find_feature(admin, project_id, name):
    page = admin.get(f"/projects/{project_id}/features/?search={name}")
    for feature in (page or {}).get("results", page if isinstance(page, list) else []):
        if feature.get("name") == name:
            return feature
    return None


def environment_feature_state(admin, env_key, feature_id):
    page = admin.get(f"/environments/{env_key}/featurestates/?feature={feature_id}")
    rows = (page or {}).get("results", page if isinstance(page, list) else [])
    rows = [r for r in rows if not r.get("identity") and not r.get("feature_segment")]
    return rows[0] if rows else None


def set_feature_state(admin, env_key, feature_id, enabled, value):
    state = environment_feature_state(admin, env_key, feature_id)
    if state is None:
        raise RuntimeError(f"no environment feature state for feature {feature_id}")
    return admin.patch(f"/environments/{env_key}/featurestates/{state['id']}/", {
        "enabled": enabled, "feature_state_value": value,
    })
