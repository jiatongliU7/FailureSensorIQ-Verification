"""Judge one normalized claim using saved literature and pump reports."""

import argparse
import json
import math
from pathlib import Path


INCONCLUSIVE = "INCONCLUSIVE"
STANCES = {"SUPPORTED": "SUPPORTS", "REFUTED": "CONTRADICTS"}
OPERATING_KEYS = ("op", "ambient_C", "scenario_id", "variant")


def read_json(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def literature_result(claim, report):
    result = {"verdict": INCONCLUSIVE, "reason": "No literature report supplied"}
    if report is None:
        return result

    verdict = report.get("verdict")
    result.update(run_id=report.get("run_id"), reported_verdict=verdict,
                  reported_reason=report.get("reason"), evidence=report.get("evidence", []))
    if report.get("input") != claim["literature_input"]:
        result["reason"] = "Literature input differs from the configured claim"
    elif report.get("status") != "completed" or verdict not in STANCES:
        result["reason"] = "Literature report has no completed conclusive verdict"
    elif report.get("demo_only") or report.get("errors"):
        result["reason"] = "Literature report contains demo evidence or execution errors"
    else:
        reviewed = set(claim.get("applicable_evidence_ids", []))
        applicable = [item for item in result["evidence"]
                      if item.get("evidence_id") in reviewed and item.get("quotes")
                      and not item.get("synthetic_demo")]
        matching = [item for item in applicable if item.get("stance") == STANCES[verdict]]
        opposed = [item for item in applicable
                   if item.get("stance") in STANCES.values()
                   and item.get("stance") != STANCES[verdict]]
        result["applicable_evidence_ids"] = [item["evidence_id"] for item in applicable]
        if matching and not opposed:
            result.update(verdict=verdict, reason="Reviewed citations support the reported verdict")
        else:
            result["reason"] = "Reviewed citations are missing or include opposing evidence"
    return result


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def simulation_result(spec, healthy, fault):
    pair = (healthy, fault)
    requests = [report.get("request", {}) for report in pair]
    result = {
        "verdict": INCONCLUSIVE,
        "model_verdict": INCONCLUSIVE,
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

    sensor, name = spec["feature"].split(".", 1)
    features = [report.get("outputs", {}).get(sensor, {}).get(name, {}) for report in pair]
    result["feature_records"] = features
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
    threshold = spec.get("threshold")
    if threshold is None:
        result["reason"] = "No prespecified decision threshold for this feature"
        return result
    if abs(delta) < threshold or delta == 0:
        result["reason"] = "Observed change falls below the decision threshold"
        return result

    verdict = "SUPPORTED" if (delta > 0) == (spec["direction"] == "increase") else "REFUTED"
    result["model_verdict"] = verdict
    if real_pump_validated:
        result.update(verdict=verdict, reason="Qualified change meets the decision threshold")
    else:
        result["reason"] = "Model prediction lacks physical or intended-use validation"
    return result


def combine(literature, simulation):
    lit, sim = literature["verdict"], simulation["verdict"]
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
