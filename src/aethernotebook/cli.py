import argparse
import json
from .service import NotebookService

def main(argv=None):
    parser = argparse.ArgumentParser(prog="aethernotebook")
    subs = parser.add_subparsers(dest="command", required=True)
    doctor = subs.add_parser("doctor", help="Inspect local capabilities without launching code")
    doctor.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = NotebookService().doctor()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["kernel_available"] and result["asset_available"] else 5

if __name__ == "__main__":
    raise SystemExit(main())
