# Company Brain desktop client

The PySide6 client includes an offline Devices demo and a separate server connection check.

## Run the mock demo

With the backend stopped and Python 3.12 on your PATH, run the following from the repository root in Windows PowerShell. The editable install runs the client from this checkout, where the fixture is available.

```powershell
cd client
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\company-brain-client.exe
```

In **Devices**, enter `LT-1042` and click **Search**. The details should show a Dell Latitude 5450 and the owner West Quay Accounting. Searching for an unknown ID clears the previous details. The demo reads [`laptop_lt_1042.json`](tests/fixtures/laptop_lt_1042.json) from disk.

## Check the live server

Start the API using the [backend setup instructions](../backend/README.md), then launch the client and click **Check server connection**. The default backend address is `http://127.0.0.1:8000`. Set `$env:COMPANY_BRAIN_API_URL` before launching to use a different base URL, such as the Nginx HTTPS address.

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

The packages include Python, the Devices demo data, and the public lab CA. The packaged app uses `https://vamk.net:33004` by default and checks `/api/health` automatically with certificate verification enabled. Open it from File Explorer for the standard lab setup. If you launch it from a terminal with `COMPANY_BRAIN_API_URL` already set, clear that override or set it to `https://vamk.net:33004` first.

On the Windows demo machine, confirm the app displays `https://vamk.net:33004/api/health` under **Server connection**. Click **Check server connection** to repeat the check and look for **Backend and database are reachable**. The build's Devices lookup uses the bundled `LT-1042` example. For a separate HTTPS check using the public CA file, follow the [Windows teammate walkthrough](../deployment/README.md#windows-teammate-walkthrough).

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

The workflow tests the bundled desktop startup, public CA loading, and the `LT-1042` demo fixture on Windows Server 2022 and Ubuntu 24.04 under X11. These are build-runner checks. For the release check, open each downloaded artifact on a teammate's PC and confirm the automatic HTTPS check succeeds without an SSH tunnel. Record the actual OS version and result here after the check.

| Environment | Result |
| --- | --- |
| Windows 11 x64, build 26300 | Local packaged startup, demo lookup, and CA loading passed. The build session could not resolve the lab hostname. The live HTTPS check on the demo machine is pending. |
| Windows Server 2022 and Ubuntu 24.04 x86-64 build runners | [Desktop build run 48137630191](https://github.com/TEEPERUNA/CCG2/actions/runs/48137630191) passed both packaging jobs and published both artifacts. |
| Windows demo machine, issue #19 teammate check | Pending. Record the Windows version, artifact run, and HTTPS result in [issue #19](https://github.com/TEEPERUNA/CCG2/issues/19). |
