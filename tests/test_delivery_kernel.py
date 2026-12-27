# SPDX-License-Identifier: Apache-2.0
"""构建所用的固定制品可以高于运行时的最低兼容修订。"""

import hashlib
import json
import runpy
from collections.abc import Callable
from pathlib import Path

import pytest

DELIVER = Path(__file__).resolve().parents[1] / "tools/deliver.py"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def delivery(tmp_path: Path) -> Callable[[Path, dict], tuple[Path, Path]]:
    """在单个测试私有的交付脚本实例中信任临时回执。"""
    files = {}
    for name in ("kernel.whl", "kernel.ghpkg"):
        path = tmp_path / name
        path.write_bytes(name.encode())
        files[name] = _sha(path)
    receipt = tmp_path / "receipt.json"
    kernel = {"version": "0.1.0-alpha.0", "revision": 5}
    receipt.write_text(json.dumps({"kernel": kernel, "files": files}))
    script = runpy.run_path(str(DELIVER))
    script["KERNEL_RECEIPTS"].add(_sha(receipt))
    return script["_kernel"]


def _recipe(minimum: int) -> dict:
    return {"requires": [{"id": "ghrah-kernel", "version": "=0.1.0-alpha.0", "revision": minimum}]}


@pytest.mark.parametrize("minimum", [4, 5])
def test_compatible_minimum(delivery, tmp_path: Path, minimum: int) -> None:
    assert delivery(tmp_path, _recipe(minimum)) == (
        tmp_path / "kernel.whl",
        tmp_path / "kernel.ghpkg",
    )


@pytest.mark.parametrize("change", [{"id": "other"}, {"version": "=0.2.0"}, {"revision": 6}])
def test_incompatible_requirement(delivery, tmp_path: Path, change: dict) -> None:
    recipe = _recipe(4)
    recipe["requires"][0].update(change)
    with pytest.raises(ValueError, match="运行依赖"):
        delivery(tmp_path, recipe)


@pytest.mark.parametrize("file", ["receipt.json", "kernel.whl", "kernel.ghpkg"])
def test_untrusted_input(delivery, tmp_path: Path, file: str) -> None:
    (tmp_path / file).write_bytes(b"changed")
    with pytest.raises(ValueError, match="不匹配"):
        delivery(tmp_path, _recipe(4))
