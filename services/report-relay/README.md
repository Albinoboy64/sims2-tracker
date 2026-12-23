# The report relay

A small web service that takes a problem report from the tracker's "Report a problem" button and files it as an
issue in a private GitHub repo that only you can see. Players don't need a GitHub account, and the GitHub key never
leaves Cloudflare: the tracker only knows the relay's address.

It runs on Cloudflare Workers' free plan. Nothing here is set up yet: this folder is the code, and the steps below
are what you do once to put it online.

## What it does

- `POST /report` takes one report (the format is in [docs/report-format.md](../../docs/report-format.md)). It checks
  it, trims and cuts each piece of text to its limit, swaps the user name in anything like `C:\Users\<name>` for
  `<user>`, and files an issue titled `7.93: <the first 60 characters of the summary>` (no labels: the version is in
  the title). The player gets back a short reference, which is also written at the top of the issue.
- Each install can send five reports a day from the same connection. The count is kept as a scrambled code (a
  hash), never as an IP address or the install's id, and is forgotten after two days.
- `GET /health` answers `ok`, so the tracker can tell whether the relay is there.
- What it never sends back to a player: the GitHub key, their IP address, or GitHub's own error messages. The IP
  address and the install's id never go in the issue either.

## Setting it up (once)

About half an hour. You need a GitHub account (you have one) and a free Cloudflare account.

### 1. The private repo for reports

1. On GitHub, press **New repository**.
2. Name it `sims2-tracker-reports`, choose **Private**, and tick **Add a README file**. Press **Create repository**.

### 2. The GitHub key (a fine-grained token)

The relay files issues with a key that can do nothing else: only issues, only in that one repo.

1. On GitHub, open your picture (top right), then **Settings**, **Developer settings**, **Personal access tokens**,
   **Fine-grained tokens**, and press **Generate new token**.
2. **Token name:** `sims2-tracker report relay`. **Expiration:** a year is a good choice. Put the end date in your
   calendar: when the key runs out, reports stop being filed (players see "The report store didn't accept the
   report") until you make a new one and do step 4.5 again.
3. **Repository access:** **Only select repositories**, and pick `sims2-tracker-reports`.
4. **Permissions:** under **Repository permissions**, set **Issues** to **Read and write**. Leave everything else
   as it is (GitHub adds **Metadata: Read-only** by itself).
5. Press **Generate token** and copy it (it starts `github_pat_`). GitHub shows it only once. Don't save it in a
   file; you'll paste it in step 4.5. If you lose it, delete it on the same page and make another.

### 3. Cloudflare and the tools

1. Make a free account at [Cloudflare](https://dash.cloudflare.com/sign-up). The free plan is enough: it allows
   100,000 requests and 1,000 count updates a day.
2. Install [Node.js](https://nodejs.org/) (the LTS version, the usual installer). Wrangler, Cloudflare's tool for
   putting a Worker online, runs on it.

### 4. Putting the relay online

Open PowerShell in this folder (`services\report-relay` in your copy of the repo; in File Explorer, Shift and
right-click the folder, then **Open in Terminal**). Then:

1. `npx wrangler login`. A browser page asks you to allow Wrangler into your Cloudflare account; press **Allow**.
   The first time, it may ask to install Wrangler: type `y`.
2. `npx wrangler kv namespace create LIMITS`. It prints a few lines with an `id = "..."`. Copy that id.
3. Copy `wrangler.example.toml` to a new file `wrangler.toml` in this folder, open it in Notepad, and paste the id in
   place of `PASTE-THE-LIMITS-ID-HERE`. Save. (The id isn't secret.)
4. `npx wrangler secret put REPO`, and when asked, type your GitHub name and the repo's, as
   `yourname/sims2-tracker-reports`.
5. `npx wrangler secret put GITHUB_TOKEN`, and paste the token from step 2.
6. `npx wrangler deploy`. At the end it prints the relay's address, something like
   `https://sims2-tracker-reports.yourname.workers.dev`. That's the address the tracker needs.
7. On Cloudflare's site, open the Worker's domain, then **Security**, **Rate limiting rules**, if your plan shows it for
   the address, and add a rule for `/report` of 10 requests a minute from one address. The relay has daily limits of its
   own (5 from one tracker, 10 from one connection, 200 in all) and refuses every report without the LIMITS store; the
   rule only stops a flood reaching it.

### 5. Checking it works

1. Open `https://<the address>/health` in a browser. It should say `ok`.
2. In the same PowerShell window, send the sample report (put your address in):

   ```powershell
   Invoke-RestMethod -Method Post -Uri https://<the address>/report -ContentType application/json -InFile sample-report.json
   ```

   It should answer `ok: True` and an `id`. On GitHub, `sims2-tracker-reports` now has an issue starting
   "7.92: Set-up check", with the same reference at the top and `<user>` in place
   of `SampleName` in the log. Close the issue.
3. If it says the service "isn't set up yet", one of the secrets is missing: do step 4.4 or 4.5 again. If it says
   the store "didn't accept the report", the token is wrong, has run out, or wasn't given the repo or the Issues
   permission: check step 2.
4. Give the address to the plan chat for the tracker's button.

## Looking after it

- **See what it's doing:** `npx wrangler tail` in this folder shows each request as it happens, with the relay's
  own notes (for example "GitHub answered 401"). It never shows the token or anyone's IP.
- **A new token:** make it as in step 2, then `npx wrangler secret put GITHUB_TOKEN` again. Nothing else changes.
- **Changing the code:** after any change to `worker.js`, run the tests (below), then `npx wrangler deploy` again.
- **Switching it off:** in the Cloudflare dashboard, open **Workers & Pages**, the relay, **Settings**, and delete
  it. The tracker's button then says the service can't be reached. Delete the token on GitHub too.

## Deleting old reports

Reports are issues in a private repo, so only you see them. Closing one doesn't delete it. To delete one, open it
and press **Delete issue** at the bottom of the right-hand column. GitHub has no button to delete many at once;
to clear all of them, delete the `sims2-tracker-reports` repo (its **Settings**, at the bottom) and make it again as
in step 1, then edit the token (step 2's page) to pick the new repo. The relay's settings stay as they are, because
the name is the same.

A six-month clean-up could be done later by a scheduled Worker. It would need a token that may delete issues,
which is more than this one can do, so it's left for a later decision.

## Tests

From the repo's top folder: `node --test services/report-relay/test` (needs Node.js; it takes under a second and
never touches the network). For a longer random-damage search (60 cases of each kind by default), run
`$env:RELAY_DAMAGE_CASES = 2000` in the same PowerShell window first.
