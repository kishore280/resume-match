import argparse
import json
from pathlib import Path

from .api import app


def main() -> None:
    p = argparse.ArgumentParser(prog="matcher.openapi", description="Write the API's OpenAPI schema.")
    p.add_argument("out", type=Path)
    a = p.parse_args()
    a.out.write_text(json.dumps(app.openapi(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
