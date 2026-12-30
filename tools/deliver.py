# SPDX-License-Identifier: Apache-2.0
"""从独立检出离线构建管理器，用固定的 Kernel 交付物验收，不加载业务源码。"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from zipfile import ZipFile

TARGET = "linux-x86_64"
PROJECT = Path(__file__).resolve().parents[1]
PACKAGE = "ghrah-service-manager"
RELEASES = {
    ("0.1.0-alpha.0", 15): "b50862d56483a84f2af31d808ac626de4d75ac61a230d48bb6e3a1b93ba0cd30",
    ("0.1.0-alpha.0", 14): "7e17a6b25b88bcd694a5f0fb87115b4b245c26fafe8731a0e309dce74ff64769",
}
STANDALONE = (
    "fixture_manifest",
    "test_release_files",
    "test_delivery_kernel",
    "test_service_preflight",
    "test_launch_inputs",
    "test_kernel_entry",
    "test_native_kernel",
    "test_agent_intents",
    "test_control_protocols",
    "test_service_policy",
    "test_service_graph",
    "test_observer_plan",
)
KERNEL_RECEIPTS = {
    "f157ff7e02256dfdaafdb4aa7c0f913fcc9ab3f55532a698ce04961c93b10fdd",
    "c90826698afb9e26a47b7ef849cab997df903444d4dfed5e1be022994dac0d46",
}


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _kernel(folder: Path, recipe: dict) -> tuple[Path, Path]:
    receipt = folder / "receipt.json"
    if _sha(receipt) not in KERNEL_RECEIPTS:
        raise ValueError("Kernel 回执摘要不匹配")
    data = json.loads(receipt.read_bytes())
    kernel = data["kernel"]
    # 回执锁定本次构建输入，配方的 revision 只规定运行时的最低修订。
    (requirement,) = recipe["requires"]
    if (
        requirement["id"] != "ghrah-kernel"
        or requirement["version"] != "=" + kernel["version"]
        or requirement["revision"] > kernel["revision"]
    ):
        raise ValueError("Kernel 制品不满足管理器的运行依赖")
    paths = []
    for suffix in (".whl", ".ghpkg"):
        (name,) = (name for name in data["files"] if name.endswith(suffix))
        path = folder / name
        if path.is_symlink() or not path.is_file() or _sha(path) != data["files"][name]:
            raise ValueError(f"Kernel 制品与回执不匹配 {name}")
        paths.append(path)
    return paths[0], paths[1]


def _commit() -> str:
    if subprocess.check_output(["git", "status", "--porcelain", "--", "."], cwd=PROJECT):
        raise ValueError("管理器含未提交改动，试构建请用 --development")
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=PROJECT, text=True).strip()


def _run(cwd: Path, *args: str | Path) -> None:
    subprocess.run(args, cwd=cwd, check=True)


def _verify(work: Path, output: Path, wheel: Path, kernel: Path, args: argparse.Namespace) -> None:
    env = work / "venv"
    py = env / "bin/python"
    _run(work, "uv", "venv", "--offline", "--python", sys.executable, env)
    _run(
        work,
        "uv",
        "pip",
        "sync",
        "--offline",
        "--python",
        py,
        "--require-hashes",
        "--find-links",
        args.wheelhouse.resolve(),
        PROJECT / "tools/test-linux-x86_64.txt",
    )
    _run(work, "uv", "pip", "install", "--offline", "--python", py, "--no-deps", kernel, wheel)
    _run(work, "uv", "pip", "check", "--python", py)
    _run(
        work,
        py,
        "-I",
        "-B",
        "-c",
        "from importlib.util import find_spec; "
        "assert not any(find_spec(k) for k in ('ghrah_subject','agentconf',"
        "'ghrah_service_manager_legacy','mei','ghrah_toolchain'))",
    )
    tests = work / "tests"
    tests.mkdir()
    for name in STANDALONE:
        shutil.copyfile(PROJECT / f"tests/{name}.py", tests / f"{name}.py")
    (work / "tools").mkdir()
    shutil.copyfile(__file__, work / "tools/deliver.py")
    shutil.copytree(PROJECT / "tests/fixtures", tests / "fixtures")
    shutil.copyfile(PROJECT / "pyproject.toml", work / "pyproject.toml")
    _run(work, py, "-I", "-B", "-m", "pytest", "-q", "-W", "error", "-ra", tests)
    shutil.copytree(tests / "fixtures", output / "inputs")
    flags = []
    if args.mei:
        flags = ["--mei", args.mei.resolve(), "--toolchain", args.toolchain.resolve()]
    _run(
        work,
        py,
        "-I",
        "-B",
        PROJECT / "tools/export_service_contract.py",
        "--out",
        output / "rules",
        *flags,
    )


def main() -> None:
    """生成经安装验证的 wheel、系统包、离线规则、启动样本和同批摘要。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel", type=Path, required=True, help="固定 Kernel 交付目录")
    parser.add_argument("--wheelhouse", type=Path, required=True, help="本地 Python 依赖归档目录")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--development", action="store_true")
    parser.add_argument("--mei", type=Path)
    parser.add_argument("--toolchain", type=Path)
    args = parser.parse_args()
    if bool(args.mei) != bool(args.toolchain):
        parser.error("下游目录须成对指定")
    dest = args.out.absolute()
    if dest.exists() or dest.is_symlink():
        parser.error("输出目录已存在")
    for name in ("PYTHONPATH", "VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT", "PYTHONOPTIMIZE"):
        os.environ.pop(name, None)
    os.environ.update(UV_OFFLINE="1", UV_PYTHON_DOWNLOADS="never", SOURCE_DATE_EPOCH="315532800")
    source = None if args.development else _commit()
    recipe = tomllib.loads((PROJECT / "ghrah/recipe.toml").read_text())["packages"][PACKAGE]
    kernel, archive = _kernel(args.kernel.resolve(), recipe)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory() as tmp,
        tempfile.TemporaryDirectory(dir=dest.parent) as stage,
    ):
        work = Path(tmp)
        output = Path(stage) / "artifacts"
        output.mkdir()
        build = work / "build"
        flags = ["--development"] if args.development else []
        _run(work, "mei", "recipe", "build", PROJECT, "--target", TARGET, "--out", build, *flags)
        info = json.loads((build / "build.json").read_bytes())
        (package,) = (build / "archives").glob("*.ghpkg")
        (wheel,) = (build / "stage/lib/service-manager").glob("*.whl")
        if (
            info["target"] != TARGET
            or not info["offline"]
            or info["source_mode"] != ("commit" if source else "development")
            or (source and {item["commit"] for item in info["sources"].values()} != {source})
        ):
            raise ValueError("构建目标、离线模式或来源不符")
        item = {"file": package.name, "size": package.stat().st_size, "sha256": _sha(package)}
        if info["archives"] != {PACKAGE: item}:
            raise ValueError("系统包与构建回执不符")
        pin = RELEASES.get((recipe["version"], recipe["revision"]))
        if pin and pin != item["sha256"]:
            raise ValueError("已交付修订的内容发生变化，请提高修订号")
        with ZipFile(wheel) as zipfile:
            if not any(".dist-info/licenses/" in name for name in zipfile.namelist()):
                raise ValueError("wheel 缺少许可证")
        for path in (package, wheel, build / "build.json"):
            shutil.copyfile(path, output / path.name)
        _verify(work, output, wheel, kernel, args)
        if source and _commit() != source:
            raise ValueError("构建期间管理器提交发生变化")
        receipt = {
            "schema": 1,
            "source": source,
            "source_mode": info["source_mode"],
            "version": recipe["version"],
            "revision": recipe["revision"],
            "target": info["target"],
            "requires": recipe["requires"],
            "packages": {
                PACKAGE: {**item, **{k: recipe[k] for k in ("version", "revision", "requires")}}
            },
            "kernel_receipt_sha256": _sha(args.kernel / "receipt.json"),
            "kernel_package_sha256": _sha(archive),
            "kernel_wheel_sha256": _sha(kernel),
            "test_lock_sha256": _sha(PROJECT / "tools/test-linux-x86_64.txt"),
            "files": {
                p.relative_to(output).as_posix(): _sha(p)
                for p in sorted(output.rglob("*"))
                if p.is_file()
            },
        }
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        sums = receipt["files"] | {"receipt.json": _sha(output / "receipt.json")}
        (output / "SHA256SUMS").write_text(
            "".join(f"{sums[name]}  {name}\n" for name in sorted(sums)), encoding="utf-8"
        )
        output.rename(dest)


if __name__ == "__main__":
    main()
