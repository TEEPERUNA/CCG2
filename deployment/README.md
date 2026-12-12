# Deployment

## Lab access

Use the assigned SSH ports for shell access. Run `hostname` and `ip -4 -br addr` to verify the container assignments. Use private IPv4 addresses for traffic between containers.

The Windows client can reach the health endpoint at `https://vamk.net:33004` without an SSH tunnel. The lab forwards TCP `33004` to LXC 1 port `80`, where Nginx serves TLS. The existing loopback HTTPS site is available through the SSH tunnel.

## Container assignments

| Project role | Service | Service port | Hostname | Private IPv4 |
| --- | --- | --- | --- | --- |
| LXC 1 | Nginx | HTTPS on TCP 80 for direct health and loopback TCP 443 for tunnel access | `harri-lamp-4` | `10.0.3.104` |
| LXC 2 | FastAPI | TCP 8000 | `harri-lamp-5` | `10.0.3.105` |
| LXC 3 | PostgreSQL | TCP 5432 | `harri-lamp-6` | `10.0.3.106` |

## Intended traffic

| Source | Destination | Protocol and port |
| --- | --- | --- |
| Windows client | LXC 1 (Nginx) | HTTPS on TCP 33004 on `vamk.net`, forwarded to `10.0.3.104:80` |
| Windows client | LXC 1 (SSH) | TCP 23004 on `vamk.net` |
| Windows client through SSH tunnel | LXC 1 (Nginx) | Local HTTPS TCP 8443 forwarded to `127.0.0.1:443` on LXC 1 |
| LXC 1 (`10.0.3.104`) | LXC 2 (`10.0.3.105`) | HTTP on TCP 8000 |
| LXC 2 (`10.0.3.105`) | LXC 3 (`10.0.3.106`) | PostgreSQL on TCP 5432 |

Restrict inbound access to ports 8000 and 5432 to the source addresses above. Apply the network and PostgreSQL settings in the lab environment.

The route lookup on LXC 1 for `10.0.3.105` selected `eth0` with source `10.0.3.104`, as expected.

## Database and setup order

- Database: `company_brain`.
- FastAPI login: `cb_api`.
- Migration login and location: agree with A. Proposed setup: `cb_migrate` on LXC 3, connecting via `127.0.0.1:5432`.
- Share passwords through the team's private credential channel.

1. Verify the container assignments and private IPv4 addresses, then configure the traffic rules.
2. Configure PostgreSQL on LXC 3 and create the database and logins.
3. Verify the `cb_api` connection from LXC 2. Have the data owner verify the migration login from the agreed host, then migrate and seed PostgreSQL.
4. Configure FastAPI on LXC 2 and verify its health endpoint from LXC 1.
5. Configure Nginx and run the Windows HTTPS check.

### Migrate and seed PostgreSQL

For a fresh deployment, confirm the `company_brain` database and migration login with the data owner. On the agreed migration host, use a checkout with `sample-data/` and install the backend dependencies in `.venv` using the [Linux setup instructions](../backend/README.md#linux-or-macos).

From `backend/`, enter the migration login's `DATABASE_URL` when prompted. For a migration run from LXC 3, the URL is `postgresql+psycopg://cb_migrate:ENCODED_DB_PASSWORD@127.0.0.1:5432/company_brain`. Use the percent-encoded password and the agreed database address.

```bash
(
    set -e
    read -r -s -p 'Migration DATABASE_URL: ' DATABASE_URL
    printf '\n'
    : "${DATABASE_URL:?Enter the agreed PostgreSQL URL}"
    export DATABASE_URL
    .venv/bin/python -m alembic upgrade head
    .venv/bin/python -m scripts.seed_dev ../sample-data --data-only
)
```

Run the import once into fresh tables. For the existing shared deployment, use the [Windows walkthrough](#windows-teammate-walkthrough) to check the running services and seeded database connection.

## FastAPI on LXC 2

Use the existing [systemd unit](../backend/deploy/company-brain-api.service). It expects the backend and its virtual environment at `/opt/company-brain/backend` and runs as the `cb` user.

Install the [environment template](company-brain.env.example) as `/etc/company-brain.env` with root ownership and mode `0600`. Set `POSTGRES_PRIVATE_IP` to `10.0.3.106` and replace `ENCODED_DB_PASSWORD` with the percent-encoded `cb_api` password. Keep the live environment file on LXC 2.

Install the unit in `/etc/systemd/system/` and run `systemctl daemon-reload` when installing or changing it. Enable and start it with `systemctl enable --now company-brain-api`. Restart the service after changing its environment. From LXC 1, check `curl -fi http://10.0.3.105:8000/api/health` and look for HTTP 200 with both health fields set to `ok`.

## Nginx on LXC 1

Install `server.crt` and `server.key` under `/etc/nginx/company-brain-tls/`. The lab CA must sign the server certificate with an IP Subject Alternative Name of `127.0.0.1` for the tunnel URL.

For a fresh lab setup without an existing CA, run the following as root on LXC 1. Keep the server and CA private keys in the protected directory. Distribute only `ca.crt` to Windows clients.

```bash
(
    set -e
    umask 077
    mkdir -m 700 /etc/nginx/company-brain-tls
    cd /etc/nginx/company-brain-tls

    openssl req -x509 -newkey rsa:3072 -nodes -days 365 \
        -keyout ca.key -out ca.crt -subj '/CN=Company Brain Lab CA' \
        -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' \
        -addext 'keyUsage=critical,keyCertSign,cRLSign'

    openssl req -new -newkey rsa:2048 -nodes \
        -keyout server.key -out server.csr -subj '/CN=127.0.0.1'

    cat > server.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=IP:127.0.0.1
EOF

    openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key \
        -CAcreateserial -out server.crt -days 90 -sha256 -extfile server.ext
)
```

Copy the [Nginx template](nginx/company-brain.conf) to `/etc/nginx/sites-available/company-brain.conf`, replace `FASTAPI_PRIVATE_IP` with `10.0.3.105`, and link the file from `/etc/nginx/sites-enabled/`. The proxy forwards `/api/health` to FastAPI as `/api/health`. Run `nginx -t && systemctl reload-or-restart nginx` to validate and apply the configuration.

## Direct HTTPS on the lab web port

A packet capture on LXC 1 showed that both HTTP and TLS connection attempts to `vamk.net:33004` arrive at `10.0.3.104:80`. Assign this listener to Nginx for direct TLS. The Apache welcome page and phpMyAdmin on this port become unavailable when Apache stops. Keep the packages installed for rollback.

1. Issue a certificate for `vamk.net` on LXC 1 using the existing Company Brain lab CA. Leave the loopback certificate in place for the tunnel.

   ```bash
   (
       set -e
       umask 077
       cd /etc/nginx/company-brain-tls
       openssl req -new -newkey rsa:2048 -nodes \
           -keyout direct.key -out direct.csr -subj '/CN=vamk.net'

       cat > direct.ext <<'EOF'
   basicConstraints=critical,CA:FALSE
   keyUsage=critical,digitalSignature,keyEncipherment
   extendedKeyUsage=serverAuth
   subjectAltName=DNS:vamk.net
   EOF

       openssl x509 -req -in direct.csr -CA ca.crt -CAkey ca.key \
           -CAcreateserial -out direct.crt -days 90 -sha256 -extfile direct.ext
   )
   ```

2. Install [company-brain-direct.conf](nginx/company-brain-direct.conf) in `/etc/nginx/sites-available/` and link it from `/etc/nginx/sites-enabled/`. Stop Apache, reload Nginx, and verify that Nginx owns the port.

   ```bash
   systemctl stop apache2
   nginx -t && systemctl reload nginx
   ss -ltnp 'sport = :80'
   ```

3. Run the direct HTTPS health check in the [Windows teammate walkthrough](#windows-teammate-walkthrough). Once verified, run `systemctl disable apache2` and confirm Nginx is enabled with `systemctl is-enabled nginx`. To roll back, remove the direct site symlink from `sites-enabled`, validate and reload Nginx, then run `systemctl enable --now apache2`.

### Direct Windows laptop lookup

The repository template forwards `/api/health`. On the lab deployment, add the following
block inside the direct listener's `server` block, alongside the health route. Replace
`APPROVED_DEMO_VPN_IP` with the full IPv4 source address verified for the demo PC in the
Nginx access log. Keep the actual address in the LXC 1 configuration.

```nginx
location ~ ^/api/laptops/[A-Za-z0-9-]+$ {
    allow APPROVED_DEMO_VPN_IP/32;
    deny all;

    limit_except GET {
        deny all;
    }

    proxy_pass http://10.0.3.105:8000;
}
```

Run `nginx -t && systemctl reload nginx` on LXC 1. This allows GET and HEAD for exact laptop
lookups from the verified VPN exit address. The health endpoint remains available as a
separate check.

From the approved Windows demo connection, close the SSH tunnel and run:

```powershell
$ca = "$env:USERPROFILE\company-brain-ca.crt"
curl.exe -i --ssl-revoke-best-effort --cacert "$ca" https://vamk.net:33004/api/laptops/LT-1042
curl.exe -i --ssl-revoke-best-effort --cacert "$ca" https://vamk.net:33004/api/laptops/LT-0000
```

Expect HTTP 200 with West Quay Accounting for `LT-1042` and FastAPI's JSON 404 for `LT-0000`.
Repeat the `LT-1042` request from outside the allowlist and expect HTTP 403.

For the handoff, give the teammate the direct URL and the
[Windows client instructions](../client/README.md#open-the-packaged-lab-app).
The package includes the public CA. For a source checkout, set `COMPANY_BRAIN_API_URL` to
`https://vamk.net:33004` and `COMPANY_BRAIN_CA_FILE` to the local public CA file.

## Windows teammate walkthrough

1. On the Windows demo machine, close any lab SSH tunnel. Get the public lab CA from the deployment owner and save it as `company-brain-ca.crt` in your Windows user directory.
2. In PowerShell, check the deployed HTTPS endpoint using the public CA for this request.

   ```powershell
   curl.exe -fi --ssl-revoke-best-effort --cacert "$env:USERPROFILE\company-brain-ca.crt" https://vamk.net:33004/api/health
   ```

   Expect HTTP 200 and `{"status":"ok","database":"ok"}`. This checks Nginx over HTTPS and confirms that FastAPI can connect to PostgreSQL. Schannel's best-effort revocation option still checks the certificate chain and hostname.
3. Follow the [packaged app instructions](../client/README.md#open-the-packaged-lab-app) and confirm that the app shows the same health URL and **Backend and database are reachable**. For live device lookup, use the approved school VPN connection and follow the client checks for issue #9.
4. Record the tester, date, Windows version, Actions run used for the download, and both health check results in [issue #19](https://github.com/TEEPERUNA/CCG2/issues/19). Record any launch or connection error against the step where it occurred.

## Windows HTTPS check through the tunnel

Run the tunnel from Windows PowerShell using your assigned SSH account. Start it on the same PC that runs the desktop client and keep that window open while the app uses the API.

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8443:127.0.0.1:443 -p 23004 SSH_USER@vamk.net
```

In another PowerShell window, use the public CA certificate supplied by the deployment owner. If your SSH account has read access to the CA file, you can copy it directly. Run both commands from your Windows user directory.

```powershell
scp -P 23004 SSH_USER@vamk.net:/etc/nginx/company-brain-tls/ca.crt .\company-brain-ca.crt
curl.exe -fi --cacert .\company-brain-ca.crt https://127.0.0.1:8443/api/health
```

If Windows curl reports that Schannel could not determine the lab certificate's revocation status, retry with `--ssl-revoke-best-effort`. This still validates the certificate chain and the IP address. Expect HTTP 200 with `{"status":"ok","database":"ok"}`.

After [installing the desktop client](../client/README.md), open PowerShell in the repository's `client` directory. Copy the public CA certificate to this PC before launching the app. This example assumes the certificate is in your Windows user directory.

```powershell
$env:COMPANY_BRAIN_API_URL = 'https://127.0.0.1:8443'
$env:COMPANY_BRAIN_CA_FILE = Join-Path $env:USERPROFILE 'company-brain-ca.crt'
if (-not (Test-Path -LiteralPath $env:COMPANY_BRAIN_CA_FILE -PathType Leaf)) {
    throw "Copy the public lab CA certificate to $env:COMPANY_BRAIN_CA_FILE first."
}
.\.venv\Scripts\company-brain-client.exe
```

Click **Check server connection** and look for **Backend and database are reachable.**

## Acceptance checks

| Check | Result |
| --- | --- |
| LXC 2 connects to PostgreSQL on LXC 3 | Passed. `psql` connected to `10.0.3.106:5432` as `cb_api` on `company_brain` from `10.0.3.105`. |
| A connects with the migration login | Pending A's confirmation from the agreed host. |
| LXC 1 reaches FastAPI on LXC 2 | Passed. The health response reported both the API and database as `ok`. |
| Windows reaches Nginx through SSH with HTTPS verification | Passed using the lab CA and Schannel's best-effort revocation check. The school VPN was off for this test. |
| Windows curl reaches the direct HTTPS health endpoint | Passed. Nginx answered on `https://vamk.net:33004/api/health` with HTTP 200 and both health fields set to `ok`. |
| Windows desktop client reaches the direct HTTPS endpoint | Passed. The client reported **Backend and database are reachable** using the direct URL and the public lab CA. |
| Windows desktop client reaches the API and database | Passed on the laptop using its own SSH tunnel and a local copy of the public lab CA certificate. |
| GitHub Actions backend CI | [Run 48954766106](https://github.com/TEEPERUNA/CCG2/actions/runs/48954766106) passed on `main` at `2c1371c`. |
| Issue #19 teammate walkthrough | Pending a teammate's direct HTTPS and packaged client checks on the Windows demo machine. |
