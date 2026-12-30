"""Build a CycloneDX 1.5 release inventory from pinned inputs, without installing them."""
import argparse
import hashlib
import json
import re
import tomllib
from pathlib import Path
from urllib.parse import quote


def purl(kind, name, version):
    if kind == "pypi":
        name = re.sub(r"[-_.]+", "-", name).lower()
    if not name or not version:
        raise ValueError("Missing package name or version")
    return f"pkg:{kind}/{quote(name, safe='/')}@{quote(version, safe='')}"


def packages(path):
    if path.name == "package-lock.json":
        for key, pkg in json.loads(path.read_bytes())["packages"].items():
            if key and not pkg.get("link"):
                yield "npm", pkg.get("name", key.split("node_modules/")[-1]), pkg["version"]
    else:
        for pkg in tomllib.loads(path.read_text(encoding="utf-8"))["package"]:
            source = pkg.get("source")
            if source and not (isinstance(source, dict) and "virtual" in source):
                kind = "cargo" if path.name == "Cargo.lock" else "pypi"
                yield kind, pkg["name"], pkg["version"]


def inventory(locks):
    result = {}
    for path in locks:
        rows = list(packages(path))
        if not rows:
            raise ValueError(f"No dependencies in {path}")
        for row in rows:
            result.setdefault(row, set()).add(path.as_posix())
    return result


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(name, version, rows, files):
    """Include the whole lock resolution, including alternate platform dependencies."""
    components = []
    for (kind, package, release), sources in sorted(rows.items()):
        components.append({
            "type": "library", "name": package, "version": release,
            "purl": purl(kind, package, release),
            "properties": [{"name": "inventory:source", "value": key} for key in sorted(sources)],
        })
    for path in sorted(files):
        if not path.stat().st_size:
            raise ValueError(f"Empty release file {path}")
        components.append({"type": "file", "name": path.name, "version": version,
                           "hashes": [{"alg": "SHA-256", "content": sha256(path)}]})
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
        "metadata": {"component": {"type": "application", "name": name, "version": version}},
        "components": components,
    }


def write_bom(output, bom):
    output.write_text(json.dumps(bom, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{output}: {len(bom['components'])} components")


def release(directory, payload=None):
    package = json.loads(Path("package.json").read_bytes())
    version = package["version"]
    locks = sorted(Path("training").glob("*/uv.lock"))
    if not locks:
        raise ValueError("No Python environments found")
    rows = inventory([Path("package-lock.json"), *locks])
    if payload:
        target = "windows-x64"
        asset = directory / f"tuned-tensor-cli-{version}-{target}.exe"
        data = json.loads(payload.read_bytes())
        if not data["packages"] or not data["node"]:
            raise ValueError("Missing installer inventory")
        rows[("generic", "node", data["node"])] = {"installer/runtime/node.exe"}
        for mod in data["packages"]:
            rows.setdefault(("npm", mod["name"], mod["version"]), set()).add("installer/node_modules")
    else:
        target = "npm"
        asset = directory / "cli.tgz"
    write_bom(directory / f"tt-{version}-{target}.cdx.json",
              build(package["name"], version, rows, [asset]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dist", type=Path)
    parser.add_argument("--payload", type=Path)
    args = parser.parse_args()
    release(args.dist, args.payload)
