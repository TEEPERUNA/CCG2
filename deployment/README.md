# Deployment

## Lab access

The course provides SSH for shell access and HTTP for the lab web service, including its phpMyAdmin page. Group 2 assigned its three containers to the project roles below. Verify the browser-facing lab route to LXC 1 when configuring Nginx.

Log in using each SSH port assigned to the team. Run `hostname` and `ip -4 -br addr` to record the hostname and private IPv4 address. Keep the externally assigned SSH ports in the team's lab access notes. Use private IPv4 addresses for traffic between containers.

## Container assignments

| Project role | Service | Service port | Hostname | Private IPv4 |
| --- | --- | --- | --- | --- |
| LXC 1 | Nginx | TCP 443 (planned HTTPS) | `harri-lamp-4` | `10.0.3.104` |
| LXC 2 | FastAPI | TCP 8000 | `harri-lamp-5` | `10.0.3.105` |
| LXC 3 | PostgreSQL | TCP 5432 | `harri-lamp-6` | `10.0.3.106` |

## Intended traffic

| Source | Destination | Protocol and port |
| --- | --- | --- |
| Client network | LXC 1 (Nginx) | HTTPS on TCP 443 once TLS is configured |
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
3. Verify the `cb_api` connection from LXC 2. Have A verify the migration login from the agreed host, then run the migration.
4. After D2 starts FastAPI, verify `http://10.0.3.105:8000/api/health` from LXC 1. Confirm that the API uses PostgreSQL and returns HTTP 200 with `{"status":"ok","database":"ok"}`.
5. Configure the Nginx `/api/` proxy and verify the client-facing route.

## Acceptance checks

| Check | Result |
| --- | --- |
| LXC 2 connects to PostgreSQL on LXC 3 | Passed. `psql` connected to `10.0.3.106:5432` as `cb_api` on `company_brain` from `10.0.3.105`. |
| A connects with the migration login | Pending A's confirmation from the agreed host. |
| LXC 1 reaches FastAPI on LXC 2 | Pending D2 starting FastAPI on port `8000`. |
