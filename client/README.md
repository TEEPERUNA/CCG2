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
