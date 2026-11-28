"""Generate the official Hello Neighbor example for a real BRD2703A, BLE only."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import yaml

ROOT = Path.cwd()
DIAG = ROOT / "diagnostics"
DIAG.mkdir(exist_ok=True)


def run(*args, cwd=ROOT):
    print("+", " ".join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), cwd=cwd, check=True)


def location(package):
    result = subprocess.check_output(["slt", "where", package], text=True).strip()
    path = Path(result)
    if not path.is_dir():
        raise RuntimeError(f"Invalid installed location for {package}: {result}")
    print(package, "=>", path, flush=True)
    return path


def executable(package, name):
    root = location(package)
    candidates = [p for p in root.rglob(name) if p.is_file() and os.access(p, os.X_OK)]
    if len(candidates) != 1:
        raise RuntimeError(f"Expected one {name} in {root}, found {candidates}")
    return candidates[0]


def main():
    sdk = location("simplicity-sdk")
    sidewalk = location("sidewalk")
    slc = executable("slc-cli", "slc")
    gcc = executable("gcc-arm-none-eabi", "arm-none-eabi-gcc")
    cmake = executable("cmake", "cmake")
    ninja = executable("ninja", "ninja")
    commander = executable("commander", "commander")
    java = executable("java21", "java")
    os.environ["JAVA_HOME"] = str(java.parent.parent)
    os.environ["POST_BUILD_EXE"] = str(commander)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["CMAKE_EXPORT_COMPILE_COMMANDS"] = "ON"
    os.environ["PATH"] = os.pathsep.join(map(str, [java.parent,
        slc.parent, gcc.parent, cmake.parent, ninja.parent, commander.parent])) + os.pathsep + os.environ["PATH"]
    for tool in (slc, gcc, cmake, ninja, commander):
        run(tool, "--version")
    run("java", "--version")
    templates = list(sidewalk.rglob("amazon_sidewalk_soc_hello_neighbor.slcp"))
    if len(templates) != 1:
        raise RuntimeError(f"Expected one official Hello Neighbor template: {templates}")
    original = templates[0]
    doc = yaml.safe_load(original.read_text())
    shutil.copy2(original, DIAG / "upstream.slcp")
    doc["project_name"] = "brd2703a_sidewalk_ble"
    doc["label"] = "BRD2703A Sidewalk BLE prototype"
    doc["quality"] = "experimental"
    # One real USER button. Make the port explicitly single-button even when
    # upstream uses a conditional BTN1. Never map BTN1 to RESET or another pin.
    doc["component"] = [c for c in doc["component"] if
        not (c["id"] == "simple_button" and "btn1" in c.get("instance", []))
        and not c["id"].startswith("sidewalk_subghz_")
        and c["id"] not in ("sidewalk_assistant", "sidewalk_application_tab")]
    doc["tag"] = [t for t in doc.get("tag", []) if t != "hwfilter:!board:board:pn:BRD2703"]
    # Configurator/Assistant files are GUI integration, not device identity.
    doc.pop("ui_hints", None)
    doc.pop("config_file", None)
    # SLC can declare the same configuration with different board conditions.
    # Preserve those entries (notably the 16 KiB xG24 BLE FreeRTOS heap).
    doc["configuration"] = [c for c in doc.get("configuration", [])
                            if c["name"] != "SL_SIDEWALK_COMMON_DEFAULT_LINK_TYPE"]
    doc["configuration"].append({"name": "SL_SIDEWALK_COMMON_DEFAULT_LINK_TYPE",
                                 "value": "SL_SIDEWALK_LINK_BLE"})
    # Keep the adapted file beside upstream so SDK-relative paths stay valid.
    adapted = original.with_name("brd2703a_sidewalk_ble.slcp")
    adapted.write_text(yaml.safe_dump(doc, sort_keys=False))
    shutil.copy2(adapted, DIAG / "adapted.slcp")
    generated = ROOT / "build" / "brd2703a_sidewalk_ble"
    run(slc, "generate", adapted, "--slconf=user.slconf", "--with=brd2703a",
        "--output-type=cmake", "--toolchain=gcc", "--new-project", "--copy-sources", "-d", generated)
    for name in ("sl_component_catalog.h", "sl_simple_button_btn0_config.h",
                 "sl_sidewalk_common_config.h", "toolchain.cmake",
                 "autogen_toolchain.cmake", "CMakePresets.json"):
        matches = list(generated.rglob(name))
        for index, path in enumerate(matches):
            shutil.copy2(path, DIAG / f"{index}-{name}")
    catalogs = list(generated.rglob("sl_component_catalog.h"))
    if len(catalogs) != 1:
        raise RuntimeError("Missing or ambiguous generated component catalog")
    catalog = catalogs[0].read_text()
    for required in ("SL_CATALOG_BTN0_PRESENT", "SL_CATALOG_BLUETOOTH_PRESENT"):
        if required not in catalog:
            raise RuntimeError(f"Missing required board component: {required}")
    for forbidden in ("SL_CATALOG_BTN1_PRESENT", "SL_CATALOG_SIDEWALK_SUBGHZ_"):
        if forbidden in catalog:
            raise RuntimeError(f"Unexpected component in BLE-only port: {forbidden}")
    cmake_dir = generated / "cmake_gcc"
    run(cmake, "--workflow", "--preset", "project", cwd=cmake_dir)
    commands = list(cmake_dir.rglob("compile_commands.json"))
    if len(commands) != 1:
        raise RuntimeError("Missing or ambiguous compile command database")
    compile_text = commands[0].read_text()
    for required in ("EFR32MG24B210F1536IM48", "SL_BLE_SUPPORTED"):
        if required not in compile_text:
            raise RuntimeError(f"Missing target compiler define: {required}")
    for forbidden in ("SL_FSK_SUPPORTED", "SL_CSS_SUPPORTED"):
        if forbidden in compile_text:
            raise RuntimeError(f"Unexpected radio compiler define: {forbidden}")
    maps = list(cmake_dir.rglob("brd2703a_sidewalk_ble.map"))
    if len(maps) != 1:
        raise RuntimeError("Missing or ambiguous application linker map")
    heap = re.findall(r"^\s*\.bss\.ucHeap\s+0x[0-9a-f]+\s+(0x[0-9a-f]+)\s+.*heap_4\.c\.obj$",
                      maps[0].read_text(), re.MULTILINE)
    if len(heap) != 1 or int(heap[0], 16) != 16384:
        raise RuntimeError(f"Expected 16 KiB FreeRTOS heap for xG24 BLE, found {heap}")
    (DIAG / "target-checks.json").write_text(json.dumps({
        "part": "EFR32MG24B210F1536IM48", "ble": True, "btn0": True,
        "btn1": False, "fsk": False, "css": False, "freertos_heap_bytes": 16384},
        indent=2) + "\n")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    outputs = []
    for path in generated.rglob("*"):
        if path.is_file() and path.suffix.lower() in (".s37", ".hex", ".out", ".elf", ".map"):
            target = dist / path.name
            if target.exists():
                raise RuntimeError(f"Artifact filename collision: {path}")
            shutil.copy2(path, target)
            outputs.append({"name": target.name, "bytes": target.stat().st_size,
                            "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
    if not any(o["name"].endswith((".s37", ".hex")) for o in outputs):
        raise RuntimeError("Build completed without a flashable application image")
    manifest = {"board": "BRD2703A", "part": "EFR32MG24B210F1536IM48",
        "transport": "BLE", "sdk": "2026.6.2", "sidewalk": "2.9.3",
        "commit": os.environ.get("GITHUB_SHA"), "hardware_tested": False,
        "contains_device_identity": False, "outputs": outputs}
    (dist / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    shutil.copy2(ROOT / "pkg.lock", dist / "pkg.lock")


if __name__ == "__main__":
    main()
