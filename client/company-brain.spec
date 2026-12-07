import os
import sys
from pathlib import Path

client = Path(SPECPATH)
data = [
    (str(client / "certificates" / "company-brain-ca.crt"), "."),
    (str(client / "tests" / "fixtures" / "laptop_lt_1042.json"), "tests/fixtures"),
]
binaries = []

if sys.platform == "win32":
    import _ssl

    dll_directory = Path(_ssl.__file__).parent
    for pattern in ("libssl-3*.dll", "libcrypto-3*.dll"):
        libraries = list(dll_directory.glob(pattern))
        if len(libraries) != 1:
            raise SystemExit(f"Expected one {pattern} in {dll_directory}")
        binaries.append((str(libraries[0]), "."))
    # Keep dependency discovery from selecting a different OpenSSL on PATH.
    os.environ["PATH"] = str(dll_directory) + os.pathsep + os.environ["PATH"]

analysis = Analysis(
    [str(client / "company_brain_client" / "app.py")],
    pathex=[str(client)],
    binaries=binaries,
    datas=data,
)

exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    name="Company-Brain",
    console=False,
    upx=False,
)
