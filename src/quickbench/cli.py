from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

from docker.client import DockerClient
from docker.errors import DockerException

from quickbench.config import PROJECT_ROOT
from quickbench.docker_service.images import ImageService


def main() -> None:
    parser = argparse.ArgumentParser(prog="quickbench")
    subparsers = parser.add_subparsers(dest="command", required=True)
    image_parser = subparsers.add_parser("images")
    image_commands = image_parser.add_subparsers(dest="action", required=True)
    image_commands.add_parser("list")
    for action in ("build", "remove"):
        command = image_commands.add_parser(action)
        command.add_argument("compilers", nargs="+")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if os.name == "nt":
        parser.exit(2, "Run compiler image commands from Linux or WSL, not Windows.\n")
    try:
        client = DockerClient.from_env()
        client.ping()
    except DockerException as exc:
        parser.exit(2, f"Docker daemon unavailable: {exc}\n")
    service = ImageService(
        client,
        Path(os.environ.get("QB_COMPILER_CATALOG", PROJECT_ROOT / "compilers.toml")),
    )
    service.discover()
    if args.action == "list":
        for item in service.available():
            print(f"{item['name']:<12} {'available' if item['available'] else 'missing'}")
        return
    for compiler in args.compilers:
        if args.action == "build":
            print(f"Building {compiler} ...")
            print(service.build(compiler)["log"])
        else:
            service.remove(compiler)
            print(f"Removed {compiler}")


if __name__ == "__main__":
    main()
