// The problem-report relay: takes a report from the tracker's "Report a problem" button and files it as an issue in
// a private GitHub repo. A Cloudflare Worker in module syntax with no dependencies. The report format is in
// docs/report-format.md; set-up is in this folder's README.md.
//
// Routes: POST /report and GET /health. Secrets from the Worker's environment: GITHUB_TOKEN and REPO
// ("owner/name"). KV binding LIMITS for the daily limits; without it every report is refused.
//
// What a caller never gets back: the token, their own IP address, or GitHub's error text. Answers are always
// {"ok": true, "id": "..."} or {"ok": false, "reason": "..."}.

export const MAX_BODY = 64 * 1024;          // bytes
export const DAILY_LIMIT = 5;               // reports per sender per UTC day
export const IP_LIMIT = 10;                 // reports per connection per UTC day, whatever sender they say they are
export const TOTAL_LIMIT = 200;             // reports for the whole service per UTC day
export const FORMAT = 1;

// Longest text kept per field, in characters. Longer text is cut, not refused.
export const CAPS = {
  windows: 100,
  edition: 60,
  summary: 300,
  details: 2000,
  last_error: 2000,
  log_line: 300,
  crash: 4000,
  check: 300,
};
export const MAX_EDITIONS = 10;
export const MAX_LOG_LINES = 200;           // the last 200 are kept
export const CHECK_NAMES = ["save", "downloads", "stability"];

const TITLE_SUMMARY = 60;
const CLIENT_ID = /^[A-Za-z0-9_-]{16,64}$/;
const VERSION = /^\d{1,3}(\.\d{1,4}){0,3}[a-z]?$/;   // 7.93, 0.73b
const REPO = /^[A-Za-z0-9_.-]{1,100}\/[A-Za-z0-9_.-]{1,100}$/;
const GITHUB_API = "https://api.github.com";
const USER_AGENT = "sims2-tracker-report-relay";

// Plain-words reasons, kept in one place so the tests and docs/report-format.md can name them.
export const REASONS = {
  notFound: "There's nothing here.",
  method: "That method isn't allowed here.",
  tooBig: "The report is too big.",
  notJson: "The report isn't valid JSON.",
  notObject: "The report must be a JSON object.",
  format: "The report format isn't one this service knows.",
  limit: "You've sent the most reports allowed today. Try again tomorrow.",
  notSetUp: "The report service isn't set up yet.",
  unreachable: "Couldn't reach the report store. Try again later.",
  refused: "The report store didn't accept the report. Try again later.",
  busy: "The report store is busy. Try again later.",
  broken: "Something went wrong on the report service. Try again later.",
};

class Refusal extends Error {
  constructor(status, reason) {
    super(reason);
    this.status = status;
    this.reason = reason;
  }
}

function json(status, value, headers = {}) {
  return new Response(JSON.stringify(value), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...headers },
  });
}

function refuse(status, reason, headers) {
  return json(status, { ok: false, reason }, headers);
}

// ---- Reading the body ----

async function readCapped(request, limit) {
  const declared = request.headers.get("content-length");
  if (declared !== null && /^\d+$/.test(declared) && Number(declared) > limit) {
    throw new Refusal(413, REASONS.tooBig);
  }
  if (!request.body) return new Uint8Array(0);
  const reader = request.body.getReader();
  const parts = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > limit) {
      try { await reader.cancel(); } catch { /* the stream is dropped either way */ }
      throw new Refusal(413, REASONS.tooBig);
    }
    parts.push(value);
  }
  const out = new Uint8Array(size);
  let at = 0;
  for (const p of parts) { out.set(p, at); at += p.byteLength; }
  return out;
}

function parseBody(bytes) {
  let text;
  try {
    text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: false }).decode(bytes);
  } catch {
    throw new Refusal(400, REASONS.notJson);
  }
  let value;
  try {
    value = JSON.parse(text);
  } catch {
    throw new Refusal(400, REASONS.notJson);
  }
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new Refusal(400, REASONS.notObject);
  }
  return value;
}

// ---- Cleaning text ----

// C0 and C1 control characters, and the direction overrides that can make text read differently from what it is.
const CONTROL = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F-\u009F\u202A-\u202E\u2066-\u2069]/g;
const LINE_BREAK = /\r\n?|\n|\u2028|\u2029/g;

// A Windows user folder (C:\Users\<name>, also with forward or doubled slashes, the old "Documents and Settings",
// and with no drive letter, as in %SystemDrive%\Users\<name>, a UNC path or a log line cut short): the name becomes
// <user>. A second guard; the app removes names before sending.
const USER_PATH = /((?:^|[\\/:%])(?:Users|Documents and Settings)(?:\\+|\/+))([^\\/:*?"<>|\r\n]+)/gim;

export function scrubPaths(text) {
  return text.replace(USER_PATH, (whole, start, name) => (name === "<user>" ? whole : `${start}<user>`));
}

function cut(text, max) {
  // By characters, not UTF-16 units, so an emoji or accented letter is never split in half.
  const chars = Array.from(text);
  return chars.length > max ? chars.slice(0, max).join("") : text;
}

function cleanLine(text, max) {
  return cut(scrubPaths(text.replace(LINE_BREAK, " ").replace(CONTROL, "")).trim(), max);
}

function cleanBlock(text, max) {
  return cut(scrubPaths(text.replace(LINE_BREAK, "\n").replace(CONTROL, "")).trim(), max);
}

// ---- Checking the report ----

function need(ok, field, what) {
  if (!ok) throw new Refusal(400, `The report's ${field} ${what}.`);
}

function text(report, field, max, { block = false, required = true, nonEmpty = false } = {}) {
  const value = report[field];
  if (value === undefined || value === null) {
    need(!required, field, "is missing");
    return null;
  }
  need(typeof value === "string", field, "must be text");
  const out = block ? cleanBlock(value, max) : cleanLine(value, max);
  if (nonEmpty) need(out.length > 0, field, "is empty");
  return out;
}

// Checks a parsed report and gives back a clean copy with only the known fields. Throws a Refusal (400) naming the
// first field that's wrong.
export function checkReport(report) {
  need(report.format !== undefined, "format", "is missing");
  if (report.format !== FORMAT) throw new Refusal(400, REASONS.format);

  need(report.client_id !== undefined && report.client_id !== null, "client_id", "is missing");
  need(typeof report.client_id === "string", "client_id", "must be text");
  const clientId = report.client_id.trim();
  need(CLIENT_ID.test(clientId), "client_id", "must be 16 to 64 letters, digits, - or _");

  need(report.version !== undefined && report.version !== null, "version", "is missing");
  need(typeof report.version === "string", "version", "must be text");
  const version = report.version.trim();
  need(VERSION.test(version), "version", "must look like 7.93");

  const windows = text(report, "windows", CAPS.windows);

  need(report.editions !== undefined && report.editions !== null, "editions", "is missing");
  need(Array.isArray(report.editions), "editions", "must be a list");
  need(report.editions.every((e) => typeof e === "string"), "editions", "must be a list of text");
  const editions = report.editions.slice(0, MAX_EDITIONS).map((e) => cleanLine(e, CAPS.edition)).filter(Boolean);

  need(report.studio !== undefined && report.studio !== null, "studio", "is missing");
  need(typeof report.studio === "boolean", "studio", "must be true or false");

  const summary = text(report, "summary", CAPS.summary, { nonEmpty: true });
  const details = text(report, "details", CAPS.details, { block: true });
  const lastError = text(report, "last_error", CAPS.last_error, { block: true });

  need(report.log !== undefined && report.log !== null, "log", "is missing");
  need(Array.isArray(report.log), "log", "must be a list");
  need(report.log.every((l) => typeof l === "string"), "log", "must be a list of text");
  const log = report.log.slice(-MAX_LOG_LINES).map((l) => cleanLine(l, CAPS.log_line));

  const crash = text(report, "crash", CAPS.crash, { block: true, required: false });

  need(report.checks !== undefined && report.checks !== null, "checks", "is missing");
  need(typeof report.checks === "object" && !Array.isArray(report.checks), "checks", "must be an object");
  const checks = {};
  for (const name of CHECK_NAMES) {
    const value = report.checks[name];
    if (value === undefined || value === null) continue;
    need(typeof value === "string", `checks.${name}`, "must be text");
    checks[name] = cleanLine(value, CAPS.check);
  }

  return {
    format: FORMAT, client_id: clientId, version, windows, editions, studio: report.studio,
    summary, details, last_error: lastError, log, crash, checks,
  };
}

// ---- Writing the issue ----

// Player text goes into code spans and fenced blocks, where GitHub doesn't turn @names into mentions, #12 into
// links or Markdown into images. The fence is always longer than any run of backticks or tildes in the text.
function fence(body) {
  const longest = Math.max(0, ...Array.from(body.matchAll(/~+/g), (m) => m[0].length));
  const marks = "~".repeat(Math.max(3, longest + 1));
  return `${marks}text\n${body}\n${marks}`;
}

function code(value) {
  if (!value) return "(none)";
  const longest = Math.max(0, ...Array.from(value.matchAll(/`+/g), (m) => m[0].length));
  const ticks = "`".repeat(longest + 1);
  return `${ticks} ${value} ${ticks}`;
}

export function issueTitle(report) {
  return `${report.version}: ${cut(report.summary, TITLE_SUMMARY)}`;
}

export function issueBody(report, reference) {
  const checks = CHECK_NAMES.filter((n) => report.checks[n] !== undefined)
    .map((n) => `- ${n[0].toUpperCase()}${n.slice(1)}: ${code(report.checks[n])}`);
  const parts = [
    `Reference: ${reference}`,
    "",
    "## About",
    "",
    `- Version: ${code(report.version)}`,
    `- Windows: ${code(report.windows)}`,
    `- Editions: ${report.editions.length ? report.editions.map(code).join(", ") : "(none)"}`,
    `- Studio: ${report.studio ? "on" : "off"}`,
    "",
    "## Summary",
    "",
    fence(report.summary),
    "",
    "## Details",
    "",
    report.details ? fence(report.details) : "(none)",
    "",
    "## Last error",
    "",
    report.last_error ? fence(report.last_error) : "(none)",
    "",
  ];
  if (report.crash) parts.push("## Crash", "", fence(report.crash), "");
  parts.push("## Checks", "", checks.length ? checks.join("\n") : "(none)", "");
  parts.push(`## Log (${report.log.length} lines)`, "", report.log.length ? fence(report.log.join("\n")) : "(none)", "");
  return parts.join("\n");
}

function newReference() {
  // 10 characters from a random UUID: enough to find one report by searching the repo, says nothing about anyone.
  return crypto.randomUUID().replace(/-/g, "").slice(0, 10);
}

async function fileIssue(env, report, reference) {
  let answer;
  try {
    answer = await fetch(`${GITHUB_API}/repos/${env.REPO}/issues`, {
      method: "POST",
      headers: {
        authorization: `Bearer ${env.GITHUB_TOKEN}`,
        accept: "application/vnd.github+json",
        "content-type": "application/json",
        "user-agent": USER_AGENT,
        "x-github-api-version": "2022-11-28",
      },
      body: JSON.stringify({
        title: issueTitle(report),
        body: issueBody(report, reference),
        // No labels (owner's decision, phase 4c): the version is in the title, and a fine-grained token that can
        // only write issues may not be allowed to make new labels.
      }),
    });
  } catch (e) {
    console.error(`GitHub couldn't be reached: ${e && e.name}`);
    throw new Refusal(502, REASONS.unreachable);
  }
  if (answer.status === 201) return;
  // The status goes in the Worker's own log for the owner; GitHub's words never go back to the caller.
  console.error(`GitHub answered ${answer.status} when filing ${reference}`);
  if (answer.status === 429 || (answer.status === 403 && answer.headers.get("x-ratelimit-remaining") === "0")) {
    throw new Refusal(503, REASONS.busy);
  }
  if (answer.status >= 500) throw new Refusal(502, REASONS.unreachable);
  throw new Refusal(502, REASONS.refused);
}

// ---- The daily limit ----

async function sha256Hex(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

function secondsToMidnight(now) {
  const next = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1);
  return Math.max(1, Math.ceil((next - now.getTime()) / 1000));
}

// The key is a hash, so the KV store never holds an IP address or a client id.
export async function limitKey(clientId, ip, now) {
  const day = now.toISOString().slice(0, 10);
  return `limit:${day}:${await sha256Hex(`${clientId}|${ip}|${day}`)}`;
}

// The connection's own count (any sender) and the whole service's: a sender's id is whatever the caller says it is.
export async function ipKey(ip, now) {
  const day = now.toISOString().slice(0, 10);
  return `limit:${day}:${await sha256Hex(`ip|${ip}|${day}`)}`;
}

export function totalKey(now) {
  return `limit:${now.toISOString().slice(0, 10)}:all`;
}

// Without the store there'd be no limit at all, so reports are refused.
async function usedToday(env, key) {
  if (!env.LIMITS) {
    console.error("No LIMITS binding, so reports are refused");
    throw new Refusal(503, REASONS.notSetUp);
  }
  try {
    const n = Number.parseInt((await env.LIMITS.get(key)) || "0", 10);
    return Number.isFinite(n) && n > 0 ? n : 0;
  } catch (e) {
    console.error(`The LIMITS store couldn't be read, so reports are refused: ${e && e.name}`);
    throw new Refusal(503, REASONS.busy);
  }
}

// Counted before the report is filed, so it counts even if two arrive together or the filing is slow; put back if it
// wasn't filed.
async function setCount(env, key, n) {
  try {
    await env.LIMITS.put(key, String(n), { expirationTtl: 2 * 24 * 60 * 60 });
    return true;
  } catch (e) {
    console.error(`The LIMITS store couldn't be written: ${e && e.name}`);
    return false;
  }
}

// ---- Routes ----

async function report(request, env) {
  const body = parseBody(await readCapped(request, MAX_BODY));
  const clean = checkReport(body);

  if (typeof env.GITHUB_TOKEN !== "string" || !env.GITHUB_TOKEN.trim() ||
      typeof env.REPO !== "string" || !REPO.test(env.REPO)) {
    console.error("GITHUB_TOKEN or REPO is missing or not in the right form");
    throw new Refusal(503, REASONS.notSetUp);
  }

  const now = new Date();
  const ip = request.headers.get("cf-connecting-ip") || "unknown";
  const counts = [
    [await limitKey(clean.client_id, ip, now), DAILY_LIMIT, 429, REASONS.limit],
    [await ipKey(ip, now), IP_LIMIT, 429, REASONS.limit],
    [totalKey(now), TOTAL_LIMIT, 503, REASONS.busy],
  ];
  const used = [];
  for (const [key, most, status, reason] of counts) {
    const n = await usedToday(env, key);
    if (n >= most) {
      if (status === 503) console.error("The whole service's daily limit is reached");
      return refuse(status, reason, { "retry-after": String(secondsToMidnight(now)) });
    }
    used.push(n);
  }
  for (let i = 0; i < counts.length; i++) {
    if (!(await setCount(env, counts[i][0], used[i] + 1))) throw new Refusal(503, REASONS.busy);
  }

  const reference = newReference();
  try {
    await fileIssue(env, clean, reference);
  } catch (e) {
    for (let i = 0; i < counts.length; i++) await setCount(env, counts[i][0], used[i]);
    throw e;
  }
  return json(200, { ok: true, id: reference });
}

export default {
  async fetch(request, env) {
    try {
      const path = new URL(request.url).pathname.replace(/\/+$/, "") || "/";
      if (path === "/health") {
        if (request.method !== "GET" && request.method !== "HEAD") {
          return refuse(405, REASONS.method, { allow: "GET, HEAD" });
        }
        return new Response(request.method === "HEAD" ? null : "ok", {
          status: 200,
          headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" },
        });
      }
      if (path === "/report") {
        if (request.method !== "POST") return refuse(405, REASONS.method, { allow: "POST" });
        return await report(request, env || {});
      }
      return refuse(404, REASONS.notFound);
    } catch (e) {
      if (e instanceof Refusal) return refuse(e.status, e.reason);
      console.error(`Unexpected failure: ${e && e.name}`);
      return refuse(500, REASONS.broken);
    }
  },
};
