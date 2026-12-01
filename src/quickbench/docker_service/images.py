from __future__ import annotations

import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from quickbench.config import PROJECT_ROOT
from quickbench.docker_service.catalog import load_catalog
from quickbench.quick.service import compiler_capabilities

logger = logging.getLogger(__name__)
IMAGE_PREFIX = "quickbench/compiler:"
LABEL_NAME = "org.quickbench.compiler"


class ImageService:
    def __init__(self, client: Any, catalog_path: Path) -> None:
        self.client = client
        self.catalog_path = catalog_path
        self.catalog = load_catalog(catalog_path)
        self._present: set[str] = set()

    def discover(self) -> list[dict[str, Any]]:
        if self.client is None:
            self._present = set()
            return self.available()
        found = self.client.images.list(filters={"label": LABEL_NAME})
        self._present = {image.labels[LABEL_NAME] for image in found if image.labels and image.labels.get(LABEL_NAME) in self.catalog}
        return self.available()

    def available(self) -> list[dict[str, Any]]:
        return [
            {
                "name": name,
                "family": entry["family"],
                "version": entry["version"],
                "available": name in self._present,
                **compiler_capabilities(name),
                "supports_libcxx": entry["family"] == "clang",
            }
            for name, entry in sorted(
                self.catalog.items(),
                key=lambda pair: (pair[1]["family"] != "clang", -int(pair[1]["version"])),
            )
        ]

    def image_name(self, compiler: str) -> str:
        if compiler not in self.catalog:
            raise ValueError("Unknown compiler")
        return f"{IMAGE_PREFIX}{compiler}"

    def contains(self, compiler: str) -> bool:
        return compiler in self._present

    def build(self, compiler: str, on_progress: Callable[[str], None] | None = None) -> dict[str, Any]:
        if self.client is None:
            raise RuntimeError("Docker daemon is unavailable")
        entry = self.catalog.get(compiler)
        if entry is None:
            raise ValueError("Unknown compiler")
        dockerfile = PROJECT_ROOT / entry["dockerfile"]
        if not dockerfile.is_file():
            raise RuntimeError(f"Compiler Dockerfile does not exist: {dockerfile}")
        tag = self.image_name(compiler)
        logs = self.client.api.build(
            path=str(PROJECT_ROOT),
            dockerfile=str(dockerfile.relative_to(PROJECT_ROOT)),
            tag=tag,
            buildargs=entry.get("build_args", {}),
            labels={
                LABEL_NAME: compiler,
                "org.quickbench.family": entry["family"],
                "org.quickbench.version": entry["version"],
            },
            rm=True,
            decode=True,
        )
        build_output = []
        last_progress = time.monotonic()
        for item in logs:
            if "error" in item:
                raise RuntimeError(item["error"])
            if "stream" in item:
                build_output.append(item["stream"])
                now = time.monotonic()
                if on_progress is not None and now - last_progress >= 0.5:
                    on_progress("".join(build_output)[-100_000:])
                    last_progress = now
        if on_progress is not None:
            on_progress("".join(build_output)[-100_000:])
        self._present.add(compiler)
        logger.info("Built compiler image %s", tag)
        return {"compiler": compiler, "image": tag, "log": "".join(build_output)[-100_000:]}

    def remove(self, compiler: str) -> None:
        if self.client is None:
            raise RuntimeError("Docker daemon is unavailable")
        self.client.images.remove(self.image_name(compiler), force=False)
        self._present.discard(compiler)
