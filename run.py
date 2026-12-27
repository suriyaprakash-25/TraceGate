import argparse
import json
from pathlib import Path

from app.main import run_investigation
from app.reporting.trace_export import build_reasoning_trace, export_reasoning_trace
from app.security import READ_ONLY_MODE_LABEL


import utils.transport
import utils.session
def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="TraceGate — Read-only LangGraph incident investigation & approval-package advisor."
    )
    parser.add_argument(
        "--bundle",
        type=Path,
        default=Path("data/practice_incidents/incident_001"),
        help="Path to an incident bundle directory (default: data/practice_incidents/incident_001).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs"),
        help="Directory where approval_package.json/.md (and optional trace) are exported.",
    )
    parser.add_argument(
        "--mode",
        choices=("deterministic", "llm"),
        default="deterministic",
        help="Execution mode: deterministic offline rules (default) or llm with safe fallback.",
    )
    parser.add_argument(
        "--trace",
        action="store_true",
        help="Also export standalone reasoning_trace.json into the incident output folder.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None):
    args = _parse_args(argv)
    bundle_path = args.bundle
    deterministic_mode = args.mode == "deterministic"

    print("\n================================")
    print("           TRACEGATE")
    print("  LangGraph Investigation Engine")
    print(f"  {READ_ONLY_MODE_LABEL}")
    print("================================\n")

    result = run_investigation(
        bundle_path=bundle_path,
        export_dir=args.output_dir,
        deterministic_mode=deterministic_mode,
    )

    print(f"Final status: {result['final_status']}\n")
    print("WORKFLOW TRACE")
    print("--------------")
    for entry in result.get("trace", []):
        print(
            f"  [{entry['outcome'].upper():7s}] {entry['stage']:24s} "
            f"({entry['duration_ms']:.2f} ms) - {entry['detail']}"
        )

    print("\nCLASSIFICATION")
    print("--------------")
    print(json.dumps(result.get("classification", {}), indent=2))

    print("\nDIAGNOSIS")
    print("---------")
    print(json.dumps(result.get("diagnosis"), indent=2))

    if "exported_paths" in result:
        print("\nAPPROVAL PACKAGE EXPORTED")
        print("-------------------------")
        print(f"JSON:     {result['exported_paths']['json']}")
        print(f"Markdown: {result['exported_paths']['markdown']}")
        inc_out_dir = Path(result["exported_paths"]["json"]).parent
    else:
        inc_id = str((result.get("normalized_signal") or {}).get("incident_id") or "INCIDENT")
        inc_out_dir = args.output_dir / inc_id

    if args.trace:
        trace_path = export_reasoning_trace(build_reasoning_trace(result), inc_out_dir)
        print(f"Trace:    {trace_path}")


if __name__ == "__main__":
    main()
