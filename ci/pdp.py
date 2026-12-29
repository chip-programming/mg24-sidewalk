"""Compile Silicon Labs' stock RAM PDP and check its load image before export."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tomllib

from build import DIAG, ROOT, executable, location, run

PART = "EFR32MG24B210F1536IM48"
NAME = "amazon_sidewalk_soc_pdp"
LOW, HIGH = 0x20000000, 0x20040000


def check_ram(path):
    """Verify every S3 record plus the initial stack and reset vector."""
    spans = []
    end = LOW
    done = False
    for line in path.read_text(encoding="ascii").splitlines():
        raw = bytes.fromhex(line[2:])
        if done or len(raw) != raw[0] + 1 or sum(raw) % 256 != 255:
            raise ValueError("Invalid S-record checksum or framing")
        if line[:2] in ("S0", "S5", "S6"):
            continue
        if line.startswith("S7"):
            done = True
            continue
        if not line.startswith("S3") or len(raw) <= 6:
            raise ValueError("Expected addressed S3 data")
        addr, data = int.from_bytes(raw[1:5], "big"), raw[5:-1]
        if addr < end or addr + len(data) > HIGH:
            raise ValueError(f"Overlapping or non-SRAM load at {addr:#x}")
        spans.append((addr, data))
        end = addr + len(data)
    if not done or not spans:
        raise ValueError("Incomplete RAM image")
    base, vector = spans[0]
    sp, pc = struct.unpack_from("<II", vector)
    if (base % 512 or sp % 8 or not LOW < sp <= HIGH or not pc & 1
            or not any(a <= pc - 1 < a + len(data) for a, data in spans)):
        raise ValueError("Invalid PDP vector table")
    return dict(base=hex(base), end_exclusive=hex(end), stack=hex(sp), reset=hex(pc))


def main():
    sdk = location("sidewalk")
    slc = executable("slc-cli", "slc")
    gcc = executable("gcc-arm-none-eabi", "arm-none-eabi-gcc")
    cmake = executable("cmake", "cmake")
    ninja = executable("ninja", "ninja")
    commander = executable("commander", "commander")
    java = executable("java21", "java")
    os.environ.update(JAVA_HOME=str(java.parent.parent), POST_BUILD_EXE=str(commander),
                      QT_QPA_PLATFORM="offscreen", CMAKE_EXPORT_COMPILE_COMMANDS="ON")
    os.environ["PATH"] = os.pathsep.join([str(p.parent) for p in
        (java, slc, gcc, cmake, ninja, commander)] + [os.environ["PATH"]])
    templates = list(sdk.rglob(NAME + ".slcp"))
    if len(templates) != 1:
        raise RuntimeError("Expected the stock Silicon Labs PDP project")
    source = templates[0]
    upstream = source.read_bytes()
    if b"sidewalk_pdp_ram_linker" not in upstream:
        raise RuntimeError("Expected the non-ROW RAM template")
    gen = ROOT / "build" / NAME
    run(slc, "generate", source, "--slconf=user.slconf", "--with=brd2703a",
        "--output-type=cmake", "--toolchain=gcc", "--new-project", "--copy-sources", "-d", gen)
    if source.read_bytes() != upstream:
        raise RuntimeError("The SDK project changed during generation")
    cmake_dir = gen / "cmake_gcc"
    run(cmake, "--workflow", "--preset", "project", cwd=cmake_dir)
    commands, = cmake_dir.rglob("compile_commands.json")
    if PART not in commands.read_text():
        raise ValueError("Unexpected compiler target")
    elf, = cmake_dir.rglob("*.out")
    symbols = subprocess.check_output([gcc.with_name("arm-none-eabi-nm"), elf], text=True)
    for required in ("_SEGGER_RTT", "sl_sid_pdp_on_dev_cert_gen_gen_csr"):
        if required not in symbols:
            raise RuntimeError(f"Required PDP symbol absent: {required}")
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    image = out / "brd2703a_sidewalk_pdp.s37"
    run(gcc.with_name("arm-none-eabi-objcopy"), "-O", "srec", "--srec-forceS3", elf, image)
    memory = check_ram(image)
    shutil.copy2(elf, out / "brd2703a_sidewalk_pdp.out")
    versions = tomllib.loads((ROOT / "pkg.lock").read_text())["dependency"]
    manifest = dict(board="BRD2703A", part=PART, purpose="generator", transport="RTT",
                    template=source.name, template_sha256=hashlib.sha256(upstream).hexdigest(),
                    commit=os.environ["GITHUB_SHA"], hardware_tested=False, contains_device_identity=False,
                    sdk=versions["simplicity-sdk"][0]["version"], sidewalk=versions["sidewalk"][0]["version"],
                    ram=memory, outputs=[dict(name=p.name, bytes=p.stat().st_size,
                    sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(out.iterdir())])
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
