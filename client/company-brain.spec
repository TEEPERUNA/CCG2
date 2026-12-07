import os
import re
import ssl
import sys
from pathlib import Path

client = Path(SPECPATH)
ca_file = Path(os.environ.get("COMPANY_BRAIN_CA_FILE") or Path.home() / "company-brain-ca.crt")
try:
    pem = ca_file.read_text(encoding="ascii").strip()
    if not re.fullmatch(r"-----BEGIN CERTIFICATE-----\n(?:[A-Za-z0-9+/=]+\n)+-----END CERTIFICATE-----", pem):
        raise ValueError("expected one public PEM certificate")
    if ssl.create_default_context(cafile=str(ca_file)).cert_store_stats()["x509_ca"] != 1:
        raise ValueError("the certificate is not a CA certificate")
except (OSError, ValueError) as error:
    raise SystemExit(f"Provide the public lab CA via COMPANY_BRAIN_CA_FILE ({ca_file}): {error}")

data = [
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
analysis.datas.append(("company-brain-ca.crt", str(ca_file.resolve()), "DATA"))

exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    name="Company-Brain",
    console=False,
    upx=False,
)
