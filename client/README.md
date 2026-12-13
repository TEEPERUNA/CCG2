# Company Brain desktop client

The PySide6 client includes live device lookup, customer search and records, ticket details,
searchable support guides, and a separate server connection check.

## Run the desktop client

Use the system title bar or **F11** to maximize and restore the app. In smaller windows, navigation moves to the top and the guide results stack above the reader.

With Python 3.12 on your PATH and the API running, run the following from the repository root in Windows PowerShell.

```powershell
cd client
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\company-brain-client.exe
```

In **Devices**, enter `LT-1042` and click **Search**. The details should show a Dell Latitude 5450 and the owner West Quay Accounting. Unknown IDs show `Laptop not found`; an unreachable or invalid API connection shows a connection error.

Use **Customers** to search by organisation name or customer ID. Open a result to see its contact
details, registered laptops, agreements, and tickets. The owner on a device record opens that
customer directly. Select a ticket and choose **Open selected ticket** to read its description and
resolution; tickets without a laptop or resolution are identified as such. Agreement rows show the
title, validity period, and whether the agreement is in force. Choose **Open PDF** to download the
agreement from the configured API server and open it with the system's default PDF viewer.

Use **Support guides** to search guide content by keyword or enter an exact guide ID such as
`GUIDE-103` or `guide 103`. Enter `guide` by itself to list all guides currently in force.
Select a result to read its Markdown content. Internal guide links open the linked guide in the
same view.

## Check the live server

For local development, start the API using the [backend setup instructions](../backend/README.md). A source checkout without lab settings uses `http://127.0.0.1:8000`. Set `COMPANY_BRAIN_API_URL` before launching to choose another base URL.

To use the shared deployment from a Windows source checkout on the approved demo connection, set the HTTPS URL and the path to the public lab CA before launching:

```powershell
$env:COMPANY_BRAIN_API_URL = 'https://vamk.net:33004'
$env:COMPANY_BRAIN_CA_FILE = "$env:USERPROFILE\company-brain-ca.crt"
.\.venv\Scripts\company-brain-client.exe
```

Click **Check server connection** to verify health, then search for `LT-1042` in **Devices** to verify lookup. If health passes and Devices reports HTTP 403, reconnect to the school VPN and confirm with the deployment owner that Nginx sees the approved VPN exit address.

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
| Windows 11 x64 | `Company-Brain-Windows-x64` | Connect to the school VPN from the approved demo PC, extract the download, and double-click `Company-Brain-Windows.exe`. |
| Ubuntu 24.04 desktop x86-64 | `Company-Brain-Linux-x86_64` | Extract the download and the included `.tar.gz` on your Linux filesystem. Open `Company-Brain` from the extracted folder. |

The packages include Python and the public lab CA. By default, they check `https://vamk.net:33004/api/health` automatically with certificate verification enabled. If `COMPANY_BRAIN_API_URL` is set, clear the override or set it to `https://vamk.net:33004` before launching.

On the Windows demo machine, leave the SSH tunnel closed and confirm that **Server connection** displays the direct health URL. Click **Check server connection** to repeat the check and look for **Backend and database are reachable**. With the approved school VPN connection active, enter `LT-1042` in **Devices** to load West Quay Accounting from the deployed API. For a separate HTTPS check using the public CA file, follow the [Windows teammate walkthrough](../deployment/README.md#windows-teammate-walkthrough).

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

The workflow tests the API client's error handling, bundled desktop startup, and public CA loading on Windows Server 2022 and Ubuntu 24.04 under X11. For the Windows release check, use the actual demo machine with the VPN connected and the SSH tunnel closed. Record the build and results in [issue #9](https://github.com/TEEPERUNA/CCG2/issues/9).

| Action | Expected result |
| --- | --- |
| Search for `LT-1042` | Displays West Quay Accounting. |
| Search for `LT-0000` | Displays `Laptop not found`. |
| Open the owner from `LT-1042` | Opens West Quay Accounting with its laptops, agreements, and tickets, including `HD-218`. |
| Open `HD-218` | Displays the ticket description and resolution. |
| Search for `CUST-003` and open `HD-210` | Displays its description and resolution state and identifies that it has no laptop. |
| Search for `After hours` or `GUIDE-103` in Support guides | Finds and opens `GUIDE-103`; links from other guides open their targets in the guide view. |
| Relaunch with `COMPANY_BRAIN_API_URL` set to an unreachable test address, then search | Displays a connection error. Clear the override after the test. |

| Environment | Result |
| --- | --- |
| Windows Server 2022 and Ubuntu 24.04 x86-64 build runners | [Desktop build run 48954766139](https://github.com/TEEPERUNA/CCG2/actions/runs/48954766139) passed both packaging jobs on `main` at `2c1371c` and published both artifacts. |
| Windows demo package, issue #9 | Record the three live lookup results above. |
| Windows demo machine, issue #19 teammate check | Pending. Record the Windows version, artifact run, direct HTTPS result, and packaged client's health result in [issue #19](https://github.com/TEEPERUNA/CCG2/issues/19). |
