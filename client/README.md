# Company Brain desktop client

The PySide6 client includes live Devices lookup and a separate server connection check.

## Run the desktop client

With Python 3.12 on your PATH and the API running, run the following from the repository root in Windows PowerShell.

```powershell
cd client
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\company-brain-client.exe
```

In **Devices**, enter `LT-1042` and click **Search**. The details should show a Dell Latitude 5450 and the owner West Quay Accounting. Unknown IDs show `Laptop not found`; an unreachable or invalid API connection shows a connection error.

## Check the live server

Start the API using the [backend setup instructions](../backend/README.md), then launch the client and click **Check server connection**. The default backend address is `http://127.0.0.1:8000`. Set `$env:COMPANY_BRAIN_API_URL` before launching to use a different base URL, such as the Nginx HTTPS address.

For HTTPS using a private or lab certificate authority, set `$env:COMPANY_BRAIN_CA_FILE` to the PEM certificate path before launching. The app also uses `company-brain-ca.crt` from the packaged app or the Windows user directory for `--lab`.

## Open the lab app from a Windows shortcut

After the one-time setup above, copy the public lab CA certificate to your Windows user directory as `company-brain-ca.crt`. In File Explorer, create a shortcut using this target. Replace the example path with the location of your own checkout.

```text
"C:\path\to\CCG2\client\.venv\Scripts\company-brain-client.exe" --lab
```

In the shortcut's Properties, set **Run** to **Minimized** to start the launcher console minimized. Double-click the shortcut to open the desktop window and check the lab server automatically. The shortcut is specific to the PC and checkout where it was created.

## Open the packaged lab app

Open [Desktop builds in GitHub Actions](https://github.com/TEEPERUNA/CCG2/actions/workflows/desktop-build.yml), select a successful run, and download the artifact for your OS.

| OS | Artifact | How to open |
| --- | --- | --- |
| Windows 11 x64 | `Company-Brain-Windows-x64` | Extract the download and double-click `Company-Brain-Windows.exe`. |
| Ubuntu 24.04 desktop x86-64 | `Company-Brain-Linux-x86_64` | Extract the download and the included `.tar.gz` on your Linux filesystem. Open `Company-Brain` from the extracted folder. |

The packages include Python and the public lab CA. They open the desktop window and check `https://vamk.net:33004/api/health` automatically with certificate verification enabled. **Backend and database are reachable** confirms the connection. Enter `LT-1042` in Devices to load its deployed API record and show West Quay Accounting.

On Windows, verify the executable on the actual demo machine. Smart App Control blocked an earlier unsigned build. If the machine blocks the new build, record the result and use a build permitted by that machine's policy for the demo.

## Build locally

On the target OS, use Python 3.12 x64 in a virtual environment. Put the public lab CA at `company-brain-ca.crt` in your home directory, or set `COMPANY_BRAIN_CA_FILE` to its path. From `client/`, run:

```text
python -m pip install ".[build]"
python -m PyInstaller --noconfirm company-brain.spec
```

The shared recipe writes `dist/Company-Brain.exe` on Windows and `dist/Company-Brain` on Linux. For Linux build dependencies, see the [desktop workflow](../.github/workflows/desktop-build.yml).

For CI, a repository maintainer sets the `COMPANY_BRAIN_CA_PEM` Actions variable under **Settings → Secrets and variables → Actions → Variables** to the public lab certificate in PEM format. The workflow writes it to a temporary file and packages it. When the lab CA changes, update the variable and rebuild both packages.

## Verification

The workflow tests the bundled desktop startup and public CA loading on Windows Server 2022 and Ubuntu 24.04 under X11. These are build-runner checks. For the release check, open each downloaded artifact on a teammate's PC, confirm the automatic HTTPS check succeeds, and verify `LT-1042` loads through the deployed API. Record the actual OS version and result here after the check.

| Environment | Result |
| --- | --- |
| Windows 11 x64, build 26300 | Local packaged startup, demo lookup, and CA loading passed. The build session could not resolve the lab hostname. The live HTTPS check on the demo machine is pending. |
| Ubuntu 24.04 x86-64 | Build and startup checks are pending the first GitHub Actions run. |
