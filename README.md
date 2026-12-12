# flin Google Marketing Platform MCP

Use Google Marketing Platform data in Claude Desktop: DV360 campaigns and reports,
CM360 metadata/report links, and SA360 performance. DV360 report creation and runs
save resources at Google; campaigns, budgets and targeting are not changed.

## Start in Claude Desktop on a Mac

For Apple Silicon (M1 or newer), use a current Claude Desktop supporting uv-based
extensions. The same package also supports Intel Macs. No developer tools or local
Git checkout are needed; the first launch needs internet access.

1. **Download** the [standard Claude Desktop package](https://github.com/flin-agency/flin-gmp-mcp/releases/latest/download/flin-gmp-mcp.mcpb).
   [Versioned downloads and checksums](https://github.com/flin-agency/flin-gmp-mcp/releases/latest) remain available.
2. **Install** the `.mcpb` through Claude Desktop's extension settings.
3. **Enter the settings** supplied by your administrator or password manager:
   **Google OAuth Client ID** and **Google OAuth Client Secret** (Desktop app client).
   Under **Enabled products**, select the products you use: `admin,dv360,cm360,sa360`.
   Keep **Automatic server updates** enabled. The administrator must enable the
   corresponding Google APIs; your Google account needs access to those products.
4. **Sign in:** ask Claude to run `connection_status`, then `start_google_login` if needed and show you the
   `authorization_url`. Open it yourself in the intended browser profile on the same computer
   and choose the Google account. Check `google_login_status` with the returned `login_id`.
   No MCP tool opens a browser.
5. **Test access:** run one matching discovery tool below. This is a small API read,
   not report creation. An empty successful response is possible; check access to
   the intended product/account separately. `connection_status` itself only checks
   local setup and always reports `live_access: not_checked`.

| Enabled product | Concrete access test |
| --- | --- |
| GMP Admin | `list_organizations(page_size=1)` |
| DV360 | `list_dv360_partners(page_size=1)` |
| CM360 | `list_cm360_profiles` |
| SA360 | `list_sa360_customers` |

The extension version identifies the installed starter. `connection_status.server_version`
identifies the server actually running. Compatible stable server updates load at
restart without interrupting a session or replacing saved settings. Cached/bundled
fallbacks are visible with the new starter; see [updates and compatibility](docs/desktop-extension.md#server-updates).
An older starter can require one new package import for those diagnostics or a
changed UI; the server update alone does not replace the starter. A 0.1.4 install
needs **Automatic server updates** enabled once.

[Privacy](PRIVACY.md) · [Security](SECURITY.md) · [Help and removal](SUPPORT.md)

## Supported products

| Product | Tools and data | API |
| --- | --- | --- |
| GMP Admin | Organizations and linked Analytics accounts | v1alpha |
| Display & Video 360 | Partners, advertisers, campaigns, insertion orders, line items, creatives | v4 |
| DV360 reporting | Create report queries, start runs, read status and CSV values | Bid Manager v2 |
| Campaign Manager 360 | User profiles, advertisers, campaigns, creatives with sizes/assets, saved reports and existing file metadata/URLs | v5 |
| Search Ads 360 | Customer discovery, manager hierarchy, campaign performance, custom SELECT queries and field discovery | Reporting v0 |

GA4 reporting belongs in the separate `flin-ga4-mcp`. Google Ads, Search Console
and Google Tag Manager are outside this package's scope. GMP account links are
**Analytics account links**, not a universal cross-product account directory.

No campaign mutations, account linking or arbitrary HTTP requests are exposed.
DV360 reports can be created and run, and completed CSV results can be read.
CM360 reports still return existing metadata and URLs only. SA360 returns performance rows directly.
DV360 uses v4; v5 was still labelled beta in Google's documentation when this
implementation was verified on 2026-10-30.

## Developer installation from this repository

Requires Python 3.10+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --locked --extra dev
```

Create a Google Cloud project and enable the APIs you will use:

- Google Marketing Platform Admin API (`marketingplatformadmin.googleapis.com`)
- Display & Video 360 API (`displayvideo.googleapis.com`)
- DoubleClick Bid Manager API (`doubleclickbidmanager.googleapis.com`)
- Campaign Manager 360 API (`dfareporting.googleapis.com`)
- Search Ads 360 Reporting API (`searchads360.googleapis.com`)

Configure the Google OAuth consent screen, add your account as a test user if
using Testing mode, and create an OAuth client of type **Desktop app**. The Google
account must already have access to the relevant products. OAuth consent alone
does not grant product access. CM360 also requires an API-enabled user profile.

Add this configuration to a stdio MCP client such as Claude Desktop, replacing
the checkout path and OAuth values:

```json
{
  "mcpServers": {
    "flin-gmp-mcp": {
      "command": "uv",
      "args": [
        "run", "--directory", "/absolute/path/to/flin-gmp-mcp",
        "--locked", "flin-gmp-mcp"
      ],
      "env": {
        "GOOGLE_CLIENT_ID": "your-desktop-client-id",
        "GOOGLE_CLIENT_SECRET": "your-desktop-client-secret"
      }
    }
  }
}
```

Restart your MCP client. Then ask it to:

1. Run `health_check`.
2. Run `start_google_login`, open the returned link on the same computer, and choose the
   Google account. Then run `google_login_status` with the returned `login_id`.
3. Discover IDs using `list_organizations`, `list_dv360_partners`,
   `list_cm360_profiles`, or `list_sa360_customers`.
4. Use those IDs in the corresponding data tools.

The sign-in tool returns immediately; its link expires in 180 seconds and only works
in a browser on the computer running the MCP. If it expires, start a new sign-in.
Data tools return `oauth_required` if sign-in is needed. Access tokens refresh
automatically. Use `start_google_login` to switch the selected account; the old token
is replaced only after success. The legacy `authenticate` tool remains a link-returning
alias. No OAuth token or client secret is returned.

## Install from PyPI

```bash
uvx flin-gmp-mcp@latest
```

In an MCP client, use `command: "uvx"` with `args: ["flin-gmp-mcp@latest"]`
and the same Google environment variables shown above.

## Configuration

| Variable | Required | Meaning |
| --- | --- | --- |
| `GOOGLE_CLIENT_ID` | Yes | Desktop OAuth client ID, same convention as flin Search Console |
| `GOOGLE_CLIENT_SECRET` | Yes | Desktop OAuth client secret |
| `GOOGLE_GMP_SERVICES` | No | Comma-separated subset of `admin,dv360,cm360,sa360`; defaults to all |
| `GOOGLE_GMP_TOKEN_DIR` | No | Absolute path to a dedicated private token directory |
| `GOOGLE_GMP_OAUTH_PORT` | No | Loopback port; `0` chooses an available port |
| `GOOGLE_GMP_QUOTA_PROJECT` | No | Optional quota project ID, sent as `x-goog-user-project` |

Environment variables are read from the process. `.env.example` is a reference;
`.env` files are **not automatically loaded**.

Only enabled products' scopes are requested. Disabled products return a
configuration error. After adding a product, run `start_google_login` again to grant its
scopes. A token created by a different OAuth client is rejected.

### Multiple accounts and token storage

Pass `account="work"` to `start_google_login` and subsequent calls to use a separate
Google login. Aliases use lower-case letters, digits, `_` and `-`, start with a
letter or digit, and have at most 64 characters. Omit `account` for the default
login; the name `default` is reserved.

Default directories:

- macOS: `~/Library/Application Support/flin-gmp-mcp/`
- Linux: `$XDG_CONFIG_HOME/flin-gmp-mcp/` or `~/.config/flin-gmp-mcp/`
- Windows: `%APPDATA%\flin-gmp-mcp\`

The default token is `default.json`; named accounts use `<account>.json`. Writes
are atomic and files use mode `0600` on POSIX. New directories use `0700`. Existing
directories must be owned by the user with mode `0700`; token files must be
owned by that user with mode `0600`. Unsafe storage is rejected on reads and writes.
Symlinked directories/files, hard-linked files and oversized token files are rejected. Never commit
these files. To disconnect locally, stop the server and delete the corresponding
token file; revoke the app in your Google account to invalidate its access.

## OAuth scopes and campaign protection

| Product | Scope suffixes under `https://www.googleapis.com/auth/` |
| --- | --- |
| GMP Admin | `marketingplatformadmin.analytics.read` |
| DV360 | `display-video`, `doubleclickbidmanager` |
| CM360 | `dfatrafficking`, `dfareporting` |
| SA360 | `doubleclicksearch` |

Google's 360 APIs require scopes that can also permit writes. The MCP enforces
a fixed endpoint/method allowlist: GET requests, SA360 reporting/field-search POSTs,
and Bid Manager POSTs only to create queries and run reports. Campaigns, budgets,
bids, targeting, creatives and account links cannot be changed. Report creation
and execution are marked as non-read-only, non-idempotent tools; they create saved
Google report resources. No delete or update endpoints are exposed.

## Results and pagination

Data tools return `{ "ok": true, "service": "...", "account": "...", "data": {...} }`.
`data` preserves Google's native response, including field masks, currencies,
report statuses and `nextPageToken`. The list key varies by API (`organizations`,
`advertisers`, `items`, `results`, etc.). Empty responses are valid.

Each list/search call returns **one page**. If `data.nextPageToken` is present,
pass it as `page_token` with all other arguments unchanged. Do not report the
first page as the full account total. Limits: DV360 200, Bid Manager 100,
GMP Admin 1000, CM360 1000 (local cap), SA360 data search 10000. Responses over
10 MiB are rejected; reduce the page size or selected fields. Requests have a
10-second connection and 60-second read timeout, with no automatic quota retries.
Google requests and browser sign-in run in worker threads so a slow call does not
block the MCP event loop or unrelated tool calls. Cancelling a tool does not stop
an already running HTTP request; its transport timeout still applies.

SA360 IDs are bare digits without hyphens. `login_customer_id` selects the manager
through which access is granted. `list_sa360_customers` lists directly accessible
customers only; `get_sa360_customer_clients` discovers manager children.
`get_sa360_campaign_performance` uses inclusive account-timezone dates and returns
`costMicros` in millionths of `customer.currencyCode`.

## Development

```bash
uv sync --locked --extra dev
uv run ruff check .
uv run pytest
uv build
```

Tests use mocked Google responses, including transport/authentication failures,
request contracts and a real local MCP stdio handshake. No Google credentials
are required. Live product access must be verified separately with your account.

- [Tool reference and examples](docs/mcp-usage-guide.md)
- [Testing and live verification](docs/testing.md)
- [Release checklist](docs/release.md)

## References

Implementation conventions follow
[flin Search Console](https://github.com/flin-agency/flin-google-search-console-mcp)
and [flin Google Ads](https://github.com/flin-agency/flin-google-ads-mcp).

Verified against Google's REST references and live discovery documents:

- [GMP Admin API](https://developers.google.com/marketing-platform/devguides/api/admin/v1/rest)
- [DV360 v4](https://developers.google.com/display-video/api/reference/rest/v4/advertisers/list)
- [Bid Manager v2](https://developers.google.com/bid-manager/reference/rest/v2/queries.reports/list)
- [CM360 v5](https://developers.google.com/doubleclick-advertisers/rest/v5)
- [SA360 Reporting v0](https://developers.google.com/search-ads/reporting/api/reference/rest)
- [Desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app)

MIT © flin GmbH.

### Automatic desktop server updates

The standard extension enables automatic PyPI updates at restart. The current
starter accepts stable 0.1.x releases at or above its bundled version. The boundary
covers the existing Python 3.12/stdio entry point, OAuth configuration, token format
and tool interfaces. Future 0.2/1.x interfaces are not presumed compatible. Every
release verifies the current and original 0.1.4 bundles against the new PyPI server,
including synthetic saved settings and tokens across two starts.

`connection_status` and `health_check` expose `server_version`; `health_check.version`
remains supported. New starters also report `extension_version`, `runtime_source`,
`update_status` and `fallback_active`. Old starters report unknown provenance; no
fallback claim is inferred from a version number. See [update details](docs/desktop-extension.md#server-updates).

### DV360 performance without a manually prepared report

1. Discover the advertiser ID, then reuse a matching `list_dv360_report_queries` result
   or call `create_dv360_report_query(title, advertiser_id)`.
2. Call `run_dv360_report(query_id)`. It starts asynchronously and returns the report key.
3. Check `get_dv360_report(query_id, report_id)` with pauses until `DONE` or `FAILED`.
4. Read `read_dv360_report_rows(query_id, report_id)` and follow `next_row_offset`.

New definitions default to STANDARD CSV reports for yesterday in the advertiser's
timezone, with impressions and clicks by date and advertiser. Custom metrics and
dimensions use Bid Manager `METRIC_*` and `FILTER_*` names; Google checks their
compatibility. Supply both `start_date` and `end_date` for an explicit date range.
Creation saves a query but does not run it. There is no automatic daily schedule,
email notification or sharing on newly created queries. Running an existing query
honors its existing notification settings. Reuse saved definitions for later days.

CSV downloads are capped at 10 MiB and 1000 records per returned page. Values stay
strings to preserve precision; output includes headers, totals and footer records.
Use column labels for units and currencies and never add totals to detail rows.
Downloads only use HTTPS Google Storage URLs obtained from authenticated report
metadata, without forwarding Google OAuth credentials or following redirects.
After an uncertain create/run outcome, list queries/runs before retrying to avoid
duplicates. A completed report may still reflect Google's data processing delay.

DV360 report creation and CSV reading require server version 0.1.3 or newer.
