"""Judge one normalized claim using saved literature and pump reports."""

import argparse
import json
import math
from pathlib import Path

if __package__:
    from .sensor_labels import english_feature
else:
    from sensor_labels import english_feature


INCONCLUSIVE = "INCONCLUSIVE"
STANCES = {"SUPPORTED": "SUPPORTS", "REFUTED": "CONTRADICTS"}
OPERATING_KEYS = ("op", "ambient_C", "scenario_id", "variant")


def read_json(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def literature_result(claim, report):
    result = {"verdict": INCONCLUSIVE, "conflict": False, "reason": "No literature report supplied"}
    if report is None:
        return result

    verdict = report.get("verdict")
    result.update(run_id=report.get("run_id"), reported_verdict=verdict,
                  reported_reason=report.get("reason"), evidence=report.get("evidence", []))
    if report.get("input") != claim["literature_input"]:
        result["reason"] = "Literature input differs from the configured claim"
    elif report.get("status") == "no_evidence":
        result["reason"] = "Literature search completed without usable evidence"
    elif report.get("status") != "completed":
        result["reason"] = "Literature report did not complete"
    elif report.get("demo_only") or report.get("errors"):
        result["reason"] = "Literature report contains demo evidence or execution errors"
    else:
        reviewed = set(claim.get("applicable_evidence_ids", []))
        applicable = [item for item in (result["evidence"] or [])
                      if isinstance(item, dict) and item.get("evidence_id") in reviewed
                      and not item.get("synthetic_demo")
                      and any(isinstance(q, dict) and isinstance(q.get("text"), str)
                              and q["text"].strip() for q in (item.get("quotes") or []))]
        result["applicable_evidence_ids"] = [item["evidence_id"] for item in applicable]
        # Check reviewed evidence even when the upstream verdict was inconclusive.
        stances = {item.get("stance") for item in applicable}
        if {"SUPPORTS", "CONTRADICTS"} <= stances:
            result.update(conflict=True, reason="Reviewed citations include opposing evidence")
        elif verdict in STANCES and STANCES[verdict] in stances:
            result.update(verdict=verdict, reason="Reviewed citations support the reported verdict")
        else:
            result["reason"] = "No conclusive verdict backed by reviewed citations"
    return result


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def window_error(report, name):
    """Read a qualified absolute error for this V8 window feature, never a default zero."""
    gates = report.get("numerical_gates")
    if not isinstance(gates, dict) or any(
            not isinstance(gates.get(key), dict) or gates[key].get("passed") is not True
            for key in ("steady", "fine_steady", "window")):
        return None
    window = gates["window"]
    try:
        error = window["combined_error"][name]
        budget = window["budget"][name]
    except (KeyError, TypeError):
        return None
    return error if finite(error) and finite(budget) and 0 <= error <= budget else None


def paired_detection(delta, threshold, errors, bounds=None):
    """Classify the paired change. A scalar T is fixed unless bounds are supplied."""
    result = {"detection": INCONCLUSIVE}
    if bounds is None:
        bounds = (threshold, threshold)
    if (not finite(delta) or not finite(threshold)
            or not isinstance(bounds, (list, tuple)) or len(bounds) != 2
            or not all(finite(t) for t in bounds)
            or not 0 < bounds[0] <= threshold <= bounds[1]
            or not isinstance(errors, (list, tuple)) or len(errors) != 2
            or not all(finite(e) and e >= 0 for e in errors)):
        result["reason"] = "Missing or invalid paired errors or threshold bounds"
        return result
    t_low, t_high = bounds
    error = sum(errors)
    if not finite(error) or error > 0.1 * t_low:
        result["reason"] = "Paired error exceeds the numerical budget"
        return result

    lo = max(0.0, abs(delta) - error) / t_high
    hi = (abs(delta) + error) / t_low
    if not finite(hi):
        result["reason"] = "Non-finite paired interval"
        return result
    result.update(paired_error=error, r=abs(delta) / threshold, err=error / threshold,
                  r_lo=lo, r_hi=hi)
    if lo > 1:
        result["detection"] = "DETECTABLE"
    elif hi < 1:
        # A small response alone does not establish the opposite direction.
        result.update(detection="NOT_DETECTABLE", reason="Paired interval below threshold")
    else:
        result["reason"] = "Paired interval touches or crosses the threshold"
    return result


def simulation_result(spec, healthy, fault):
    if spec.get("direction") not in ("increase", "decrease"):
        raise ValueError("direction must be increase or decrease")
    if any("case" in report or "simulation_executed" in report for report in (healthy, fault)):
        try:
            from .archive_adapter import read_pair, ArchiveInputError
        except ImportError:  # Direct `python workflow/judge.py` compatibility.
            from archive_adapter import read_pair, ArchiveInputError
        try:
            resolved, result, errors = read_pair(spec, healthy, fault)
        except ArchiveInputError as error:
            return {"verdict": INCONCLUSIVE, "model_verdict": INCONCLUSIVE,
                    "detection": INCONCLUSIVE, "feature": spec["feature"],
                    "source": "archive_lookup", "simulation_executed": False,
                    "qualification_status": "REJECTED", "error_code": error.code, "reason": str(error)}
        return decide_pair(result, resolved, errors)
    pair = (healthy, fault)
    requests = [report.get("request", {}) for report in pair]
    result = {
        "verdict": INCONCLUSIVE,
        "model_verdict": INCONCLUSIVE,
        "detection": INCONCLUSIVE,
        "run_ids": [request.get("run_id") for request in requests],
        "feature": spec["feature"],
        "threshold": spec.get("threshold"),
        "threshold_source": spec.get("threshold_source"),
        "unit": spec["unit"],
    }
    if any(report.get("execution_status") != "FINISHED" or report.get("run_status") != "SUCCESS"
           for report in pair):
        result["reason"] = "Both simulation runs must finish successfully"
        return result

    if (requests[0].get("fault_type") != "healthy" or requests[0].get("severity") != 0
            or requests[1].get("fault_type") != spec["fault_type"]
            or requests[1].get("severity") != spec["severity"]
            or any(key not in spec or any(request.get(key) != spec[key] for request in requests)
                   for key in OPERATING_KEYS)
            or any(not healthy.get(key) or healthy[key] != fault.get(key)
                   for key in ("interface_version", "model_revision"))):
        result["reason"] = "Healthy and fault runs must match the configured conditions and model"
        return result

    try:
        try:
            from .provenance import matched_sources
        except ImportError:
            from provenance import matched_sources
        verified = matched_sources(healthy, fault)
        result["source_identity"] = "HASH_MATCHED" if verified else "VERSION_ONLY_HISTORICAL_PREVIEW"
    except ValueError as error:
        result.update(error_code="MISMATCHED_NATIVE_SOURCE", reason=str(error))
        return result

    sensor, name = spec["feature"].split(".", 1)
    features = [report.get("outputs", {}).get(sensor, {}).get(name, {}) for report in pair]
    result["feature_records"] = [english_feature(item) for item in features]
    if any(item.get("path_implemented") is not True or item.get("in_valid_range") is not True
           or item.get("numerical_state") != "PASS"
           or item.get("formal_relation_feature_ready") is not True
           or item.get("unit") != spec["unit"]
           or item.get("measurement_point") != spec["measurement_point"]
           or not finite(item.get("value")) for item in features):
        result["reason"] = "Target feature is missing, unqualified, or incompatible"
        return result

    baseline, observed = [item["value"] for item in features]
    delta = observed - baseline
    result.update(healthy_value=baseline, fault_value=observed, delta=delta,
                  relative_change=delta / abs(baseline) if baseline else None)
    real_pump_validated = all(report.get("realPumpValidated") is True
           and item.get("realPumpValidated") is True
           and item.get("physical_validation_state") == "VALIDATED"
           and item.get("use_validation_state") == "VALIDATED"
           for report, item in zip(pair, features))

    result["real_pump_validated"] = real_pump_validated
    if spec.get("threshold_policy") == "registered_ACC_ORD":
        try:
            from .thresholds import resolve
        except ImportError:
            from thresholds import resolve
        try:
            spec, receipt = resolve(spec, healthy, fault, window_error)
        except (ValueError, KeyError, TypeError) as error:
            result.update(error_code="REGISTERED_THRESHOLD_NOT_READY", reason=str(error))
            return result
        result.update(threshold_policy="registered_ACC_ORD", threshold_evaluation=receipt,
                      real_pump_validated=False)
    return decide_pair(result, spec, [window_error(report, name) for report in pair])


def decide_pair(result, spec, errors):
    """Shared arithmetic; input qualification and provenance stay adapter-specific."""
    delta = result["delta"]
    result.update(threshold=spec.get("threshold"), threshold_source=spec.get("threshold_source"))
    threshold = spec.get("threshold")
    if not finite(threshold) or threshold <= 0 or not spec.get("threshold_source"):
        result["reason"] = "A positive prespecified threshold and source are required"
        return result
    if None in errors:
        result["reason"] = "Both runs require passed numerical gates and in-budget feature errors"
        return result
    bounds = spec.get("threshold_numerical_bounds", [threshold, threshold])
    if bounds is None:
        result["reason"] = "Supplied threshold bounds are null"
        return result
    result["threshold_numerical_bounds"] = bounds
    result.update(paired_detection(delta, threshold, errors, bounds))
    if result["detection"] != "DETECTABLE":
        return result

    verdict = "SUPPORTED" if (delta > 0) == (spec["direction"] == "increase") else "REFUTED"
    result["model_verdict"] = verdict
    if result["real_pump_validated"]:
        result.update(verdict=verdict, reason="Qualified change meets the decision threshold")
    else:
        result["reason"] = "Model prediction lacks physical or intended-use validation"
    return result


def combine(literature, simulation):
    lit, sim = literature["verdict"], simulation["verdict"]
    if literature.get("conflict"):
        return {"verdict": INCONCLUSIVE, "basis": "conflict"}
    if lit in STANCES and sim in STANCES:
        if lit == sim:
            return {"verdict": lit, "basis": "agreement"}
        return {"verdict": INCONCLUSIVE, "basis": "conflict"}
    if lit in STANCES:
        return {"verdict": lit, "basis": "literature_only"}
    if sim in STANCES:
        return {"verdict": sim, "basis": "simulation_only"}
    return {"verdict": INCONCLUSIVE, "basis": "insufficient_evidence"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claim", required=True)
    parser.add_argument("--healthy", required=True)
    parser.add_argument("--fault", required=True)
    parser.add_argument("--literature")
    parser.add_argument("--output")
    args = parser.parse_args()

    try:
        claim = read_json(args.claim)
        spec = claim["simulation"]
        if spec["direction"] not in ("increase", "decrease"):
            raise ValueError("direction must be increase or decrease")
        threshold = spec.get("threshold")
        if threshold is not None and (not finite(threshold) or threshold <= 0
                                      or not spec.get("threshold_source")):
            raise ValueError("threshold requires a positive number and threshold_source")
        literature = literature_result(claim, read_json(args.literature) if args.literature else None)
        simulation = simulation_result(spec, read_json(args.healthy), read_json(args.fault))
        result = {
            "claim": claim,
            "literature": literature,
            "simulation": simulation,
            "final": combine(literature, simulation),
        }
        output = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
        else:
            print(output, end="")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
