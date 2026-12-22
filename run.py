import json
from pathlib import Path

from app.main import run_investigation
from app.security import READ_ONLY_MODE_LABEL


import utils.transport
import utils.session
def main():
    bundle_path = Path("data/practice_incidents/incident_001")

    print("\n================================")
    print("           TRACEGATE")
    print("  LangGraph Investigation Engine")
    print(f"  {READ_ONLY_MODE_LABEL}")
    print("================================\n")

    result = run_investigation(
        bundle_path=bundle_path,
        export_dir=Path("outputs"),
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


if __name__ == "__main__":
    main()
