// Tests for the report relay. Run from the repo: node --test services/report-relay/test
// Nothing here touches the network: GitHub is a fake fetch, and the daily limit store is a fake KV.

import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import worker, { CAPS, DAILY_LIMIT, IP_LIMIT, TOTAL_LIMIT, MAX_BODY, MAX_LOG_LINES, REASONS, scrubPaths, checkReport, issueBody, limitKey, totalKey }
  from "../worker.js";

const TOKEN = "github_pat_TESTONLY0123456789abcdefSECRET";
const IP = "203.0.113.77";
const REPO = "someone/sims2-tracker-reports";

// ---- Fakes ----

class FakeKV {
  constructor() { this.data = new Map(); this.puts = []; }
  async get(key) { return this.data.has(key) ? this.data.get(key) : null; }
  async put(key, value, options) { this.data.set(key, value); this.puts.push({ key, value, options }); }
}

class BrokenKV {
  async get() { throw new Error("kv down"); }
  async put() { throw new Error("kv down"); }
}

let calls;       // what the fake GitHub was sent
let github;      // how the fake GitHub answers: a function of the request
let logs;        // everything the Worker wrote to the console
const realFetch = globalThis.fetch;
const realConsole = { error: console.error, warn: console.warn, log: console.log };

beforeEach(() => {
  calls = [];
  logs = [];
  github = () => new Response(JSON.stringify({ number: 1, html_url: "https://github.com/x" }), { status: 201 });
  globalThis.fetch = async (url, init) => {
    calls.push({ url: String(url), init, body: init && init.body ? JSON.parse(init.body) : null });
    return github(url, init);
  };
  for (const level of ["error", "warn", "log"]) console[level] = (...args) => logs.push(args.join(" "));
});

afterEach(() => {
  globalThis.fetch = realFetch;
  Object.assign(console, realConsole);
});

function env(extra = {}) {
  return { GITHUB_TOKEN: TOKEN, REPO, LIMITS: new FakeKV(), ...extra };
}

function goodReport(extra = {}) {
  return {
    format: 1,
    client_id: "a1b2c3d4e5f6a7b8c9d0",
    version: "7.93",
    windows: "Windows 11 23H2",
    editions: ["Legacy"],
    studio: true,
    summary: "The Sim's page shows the wrong age after a birthday",
    details: "It happened after the twins aged up.\nThe household page was fine.",
    last_error: "KeyError: 'age'",
    log: ["12:00:01 started", "12:00:05 read N001"],
    crash: "",
    checks: { save: "No problems", downloads: "3 files set aside", stability: "Fine" },
    ...extra,
  };
}

function post(body, { path = "/report", headers = {}, method = "POST" } = {}) {
  const init = { method, headers: { "content-type": "application/json", "cf-connecting-ip": IP, ...headers } };
  if (body !== undefined) init.body = typeof body === "string" || body instanceof Uint8Array ? body : JSON.stringify(body);
  return new Request(`https://relay.example.workers.dev${path}`, init);
}

async function send(body, e = env(), options) {
  const response = await worker.fetch(post(body, options), e);
  const text = await response.text();
  let parsed = null;
  try { parsed = JSON.parse(text); } catch { /* checked by the caller */ }
  return { status: response.status, text, json: parsed, headers: response.headers };
}

function assertRefused(result, status, reason) {
  assert.equal(result.status, status, result.text);
  assert.equal(result.json.ok, false);
  assert.equal(typeof result.json.reason, "string");
  if (reason !== undefined) assert.equal(result.json.reason, reason);
  assert.deepEqual(Object.keys(result.json).sort(), ["ok", "reason"]);
  assert.match(result.headers.get("content-type"), /^application\/json/);
}

function assertNothingSecret(result) {
  for (const secret of [TOKEN, IP, "Bad credentials", "documentation_url", "kv down"]) {
    assert.ok(!result.text.includes(secret), `the answer carries ${secret}: ${result.text}`);
  }
}

// ---- A good report ----

test("a good report is filed as an issue", async () => {
  const e = env();
  const r = await send(goodReport(), e);
  assert.equal(r.status, 200, r.text);
  assert.equal(r.json.ok, true);
  assert.match(r.json.id, /^[0-9a-f]{10}$/);
  assert.deepEqual(Object.keys(r.json).sort(), ["id", "ok"]);

  assert.equal(calls.length, 1);
  const call = calls[0];
  assert.equal(call.url, `https://api.github.com/repos/${REPO}/issues`);
  assert.equal(call.init.method, "POST");
  assert.equal(call.init.headers.authorization, `Bearer ${TOKEN}`);
  assert.ok(call.init.headers["user-agent"]);
  assert.equal(call.body.title, "7.93: The Sim's page shows the wrong age after a birthday");
  assert.equal(call.body.labels, undefined, "no labels: the version is in the title");
  const body = call.body.body;
  assert.ok(body.includes(`Reference: ${r.json.id}`));
  for (const heading of ["## About", "## Summary", "## Details", "## Last error", "## Checks", "## Log (2 lines)"]) {
    assert.ok(body.includes(heading), heading);
  }
  assert.ok(!body.includes("## Crash"), "an empty crash has no section");
  assert.ok(body.includes("~~~text\n12:00:01 started\n12:00:05 read N001\n~~~"));
  assert.ok(body.includes("- Studio: on"));
  assert.ok(!body.includes(IP), "the IP never goes in the issue");
  assert.ok(!body.includes("a1b2c3d4e5f6a7b8c9d0"), "the client id never goes in the issue");

  assert.deepEqual([...e.LIMITS.data.values()], ["1", "1", "1"], "one report counted: for the sender, the connection and the service");
  assert.ok(!e.LIMITS.puts[0].key.includes(IP) && !e.LIMITS.puts[0].key.includes("a1b2c3d4"));
  assert.ok(e.LIMITS.puts[0].options.expirationTtl >= 86400);
});

test("the title uses the first 60 characters of the summary", async () => {
  const summary = "x".repeat(59) + "\u00e9\u{1F600}" + "y".repeat(100);
  await send(goodReport({ summary }));
  assert.equal(calls[0].body.title, `7.93: ${"x".repeat(59)}\u00e9`);
});

test("a crash gets its own section", async () => {
  await send(goodReport({ crash: "The game stopped in Sims2EP9.exe" }));
  assert.ok(calls[0].body.body.includes("## Crash\n\n~~~text\nThe game stopped in Sims2EP9.exe\n~~~"));
});

test("a report without the optional crash field is fine", async () => {
  const report = goodReport();
  delete report.crash;
  const r = await send(report);
  assert.equal(r.status, 200, r.text);
});

test("unknown fields are dropped", async () => {
  await send(goodReport({ email: "someone@example.com", extra: { nested: true } }));
  const sent = JSON.stringify(calls[0].body);
  assert.ok(!sent.includes("someone@example.com"));
  assert.ok(!sent.includes("nested"));
});

test("unknown checks are dropped and missing ones are left out", async () => {
  await send(goodReport({ checks: { save: "ok", other: "dropped" } }));
  const body = calls[0].body.body;
  assert.ok(body.includes("- Save: ` ok `"));
  assert.ok(!body.includes("dropped") && !body.includes("Downloads:"));
});

test("text is trimmed and cut to its limit", () => {
  const clean = checkReport(goodReport({
    summary: "   padded   ",
    details: "d".repeat(CAPS.details + 50),
    windows: "w".repeat(500),
    log: Array.from({ length: MAX_LOG_LINES + 20 }, (_, i) => `${i} ${"l".repeat(400)}`),
    editions: Array.from({ length: 30 }, () => "e".repeat(100)),
  }));
  assert.equal(clean.summary, "padded");
  assert.equal(clean.details.length, CAPS.details);
  assert.equal(clean.windows.length, CAPS.windows);
  assert.equal(clean.log.length, MAX_LOG_LINES);
  assert.ok(clean.log[0].startsWith("20 "), "the most recent lines are kept");
  assert.ok(clean.log.every((l) => l.length <= CAPS.log_line));
  assert.ok(clean.editions.length <= 10 && clean.editions.every((e) => e.length === CAPS.edition));
});

test("control characters and line breaks in one-line fields are removed", () => {
  const clean = checkReport(goodReport({ summary: "a\u0000b\u0007c\nd\u202Ee", log: ["one\ntwo\r\nthree"] }));
  assert.equal(clean.summary, "abc de");
  assert.deepEqual(clean.log, ["one two three"]);
});

test("player text can't mention people, link issues or break out of its block", async () => {
  await send(goodReport({
    summary: "@octocat look at #1",
    details: "~~~\n## Fake heading\n@someone ![x](https://example.com/a.png)\n~~~~~",
    windows: "Windows `11` @admin",
  }));
  const body = calls[0].body.body;
  assert.ok(body.includes("~~~~~~text\n~~~\n## Fake heading"), "the fence is longer than any in the text");
  assert.ok(body.includes("- Windows: `` Windows `11` @admin ``"));
  assert.ok(body.includes("~~~text\n@octocat look at #1\n~~~"));
});

test("the client id and version are trimmed", async () => {
  const r = await send(goodReport({ client_id: "  a1b2c3d4e5f6a7b8c9d0  ", version: " 0.73b " }));
  assert.equal(r.status, 200, r.text);
  assert.ok(calls[0].body.title.startsWith("0.73b: "), calls[0].body.title);
});

// ---- User paths ----

test("Windows user paths lose the user's name", () => {
  const cases = [
    ["C:\\Users\\Alex\\Documents\\EA Games", "C:\\Users\\<user>\\Documents\\EA Games"],
    ["c:/users/alex/Desktop", "c:/users/<user>/Desktop"],
    ["%SystemDrive%\\Users\\alex\\x", "%SystemDrive%\\Users\\<user>\\x"],
    ["\\\\pc\\c$\\Users\\alex\\x", "\\\\pc\\c$\\Users\\<user>\\x"],
    ["Users\\alex\\Documents (a line cut short)", "Users\\<user>\\Documents (a line cut short)"],
    ["...\\Users\\alex\\x", "...\\Users\\<user>\\x"],
    ["Most Users/players never see this", "Most Users/players never see this"],
    ["MyUsers\\alex", "MyUsers\\alex"],
    ["first line\nUsers\\alex\\x on the second", "first line\nUsers\\<user>\\x on the second"],
    ["D:\\\\Users\\\\Jane Smith\\\\x", "D:\\\\Users\\\\<user>\\\\x"],
    ["C:\\Documents and Settings\\bob\\My Documents", "C:\\Documents and Settings\\<user>\\My Documents"],
    ["opened C:\\Users\\Ann", "opened C:\\Users\\<user>"],
    ["two: C:\\Users\\a\\x and C:\\Users\\b\\y", "two: C:\\Users\\<user>\\x and C:\\Users\\<user>\\y"],
    ["already C:\\Users\\<user>\\x", "already C:\\Users\\<user>\\x"],
    ["no path here", "no path here"],
    ["C:\\Program Files\\EA GAMES", "C:\\Program Files\\EA GAMES"],
  ];
  for (const [before, after] of cases) assert.equal(scrubPaths(before), after, before);
});

test("user paths are removed from every text field before filing", async () => {
  const p = "C:\\Users\\RealName\\Documents";
  await send(goodReport({
    windows: p, editions: [p], summary: p, details: p, last_error: p, log: [p], crash: p,
    checks: { save: p, downloads: p, stability: p },
  }));
  const sent = JSON.stringify(calls[0].body);
  assert.ok(!sent.includes("RealName"), sent);
  assert.ok(sent.includes("<user>"));
});

// ---- Bad input, each kind ----

const BAD = [
  ["format missing", (r) => { delete r.format; }, "The report's format is missing."],
  ["format 2", (r) => { r.format = 2; }, REASONS.format],
  ["format as text", (r) => { r.format = "1"; }, REASONS.format],
  ["client_id missing", (r) => { delete r.client_id; }],
  ["client_id a number", (r) => { r.client_id = 1234567890123456; }],
  ["client_id too short", (r) => { r.client_id = "abc"; }],
  ["client_id too long", (r) => { r.client_id = "a".repeat(65); }],
  ["client_id with a space", (r) => { r.client_id = "abcdefgh ijklmnop"; }],
  ["version missing", (r) => { delete r.version; }],
  ["version a number", (r) => { r.version = 7.93; }],
  ["version not a version", (r) => { r.version = "latest"; }],
  ["version with a comma", (r) => { r.version = "7.93,bug"; }],
  ["windows missing", (r) => { delete r.windows; }],
  ["windows a list", (r) => { r.windows = ["11"]; }],
  ["editions missing", (r) => { delete r.editions; }],
  ["editions text", (r) => { r.editions = "Legacy"; }],
  ["editions with a number", (r) => { r.editions = ["Legacy", 2]; }],
  ["studio missing", (r) => { delete r.studio; }],
  ["studio text", (r) => { r.studio = "yes"; }],
  ["summary missing", (r) => { delete r.summary; }],
  ["summary empty", (r) => { r.summary = "   "; }],
  ["summary an object", (r) => { r.summary = { a: 1 }; }],
  ["details missing", (r) => { delete r.details; }],
  ["details a number", (r) => { r.details = 5; }],
  ["last_error missing", (r) => { delete r.last_error; }],
  ["log missing", (r) => { delete r.log; }],
  ["log text", (r) => { r.log = "one line"; }],
  ["log with null", (r) => { r.log = ["a", null]; }],
  ["crash a number", (r) => { r.crash = 12; }],
  ["checks missing", (r) => { delete r.checks; }],
  ["checks a list", (r) => { r.checks = ["ok"]; }],
  ["checks.save a number", (r) => { r.checks.save = 1; }],
];

for (const [name, damage, reason] of BAD) {
  test(`refused: ${name}`, async () => {
    const report = goodReport();
    damage(report);
    const r = await send(report);
    assertRefused(r, 400, reason);
    assert.equal(calls.length, 0, "nothing sent to GitHub");
  });
}

test("refused: not JSON, not an object, empty, bad UTF-8", async () => {
  for (const body of ["{not json", "[1,2,3]", "null", "42", "\"text\"", "", new Uint8Array([0x7b, 0xff, 0xfe, 0x7d])]) {
    const r = await send(body);
    assertRefused(r, 400);
  }
  assert.equal(calls.length, 0);
});

test("a body over 64 KB is refused, by header or by size", async () => {
  const big = JSON.stringify(goodReport({ details: "x".repeat(MAX_BODY) }));
  assertRefused(await send(big), 413, REASONS.tooBig);
  // A stream with no length given is counted as it comes.
  const stream = new ReadableStream({
    start(controller) {
      for (let i = 0; i < 20; i++) controller.enqueue(new Uint8Array(8 * 1024).fill(0x20));
      controller.close();
    },
  });
  const request = new Request("https://relay.example.workers.dev/report",
    { method: "POST", body: stream, duplex: "half", headers: { "cf-connecting-ip": IP } });
  const response = await worker.fetch(request, env());
  assert.equal(response.status, 413);
  assert.equal((await response.json()).reason, REASONS.tooBig);
  // A false small length doesn't get a big body through either.
  const lying = new Request("https://relay.example.workers.dev/report",
    { method: "POST", body: big, headers: { "content-length": "10" } });
  assert.equal((await worker.fetch(lying, env())).status, 413);
  assert.equal(calls.length, 0);
});

test("a body of exactly 64 KB is read", async () => {
  const base = JSON.stringify(goodReport({ details: "" }));
  const padded = base.slice(0, -1) + " ".repeat(MAX_BODY - base.length) + "}";
  assert.equal(new TextEncoder().encode(padded).length, MAX_BODY);
  assert.equal((await send(padded)).status, 200);
});

// ---- Routes and methods ----

test("other paths get 404 and other methods 405", async () => {
  assertRefused(await send(goodReport(), env(), { path: "/" }), 404, REASONS.notFound);
  assertRefused(await send(goodReport(), env(), { path: "/reports" }), 404);
  assertRefused(await send(goodReport(), env(), { path: "/report/x" }), 404);
  for (const method of ["GET", "PUT", "DELETE", "PATCH"]) {
    const body = method === "GET" ? undefined : goodReport();
    const r = await send(body, env(), { method });
    assertRefused(r, 405, REASONS.method);
    assert.equal(r.headers.get("allow"), "POST");
  }
  assert.equal(calls.length, 0);
});

test("health answers ok", async () => {
  const response = await worker.fetch(new Request("https://relay.example.workers.dev/health"), {});
  assert.equal(response.status, 200);
  assert.equal(await response.text(), "ok");
  const head = await worker.fetch(new Request("https://relay.example.workers.dev/health", { method: "HEAD" }), {});
  assert.equal(head.status, 200);
  const posted = await worker.fetch(new Request("https://relay.example.workers.dev/health", { method: "POST" }), {});
  assert.equal(posted.status, 405);
});

// ---- The daily limit ----

test(`a sender gets ${DAILY_LIMIT} reports a day, then a clear refusal`, async () => {
  const e = env();
  for (let i = 0; i < DAILY_LIMIT; i++) assert.equal((await send(goodReport(), e)).status, 200);
  const r = await send(goodReport(), e);
  assertRefused(r, 429, REASONS.limit);
  assert.ok(Number(r.headers.get("retry-after")) > 0);
  assert.equal(calls.length, DAILY_LIMIT);
  // Another install on the same connection, and the same install elsewhere, still get through.
  assert.equal((await send(goodReport({ client_id: "zzzzzzzzzzzzzzzzzz" }), e)).status, 200);
  assert.equal((await send(goodReport(), e, { headers: { "cf-connecting-ip": "198.51.100.9" } })).status, 200);
});

test("refused and failed reports don't use up the limit", async () => {
  const e = env();
  for (let i = 0; i < 10; i++) await send(goodReport({ summary: "" }), e);
  github = () => new Response("{}", { status: 500 });
  for (let i = 0; i < 10; i++) await send(goodReport(), e);
  github = () => new Response("{}", { status: 201 });
  assert.equal((await send(goodReport(), e)).status, 200);
  assert.deepEqual([...e.LIMITS.data.values()], ["1", "1", "1"]);
});

test(`a new sender's id each time gets no further than ${IP_LIMIT} a day from one connection`, async () => {
  const e = env();
  const id = (i) => `sender-number-${String(i).padStart(4, "0")}`;
  for (let i = 0; i < IP_LIMIT; i++) assert.equal((await send(goodReport({ client_id: id(i) }), e)).status, 200);
  assertRefused(await send(goodReport({ client_id: id(99) }), e), 429, REASONS.limit);
  assert.equal(calls.length, IP_LIMIT);
  assert.equal((await send(goodReport({ client_id: id(99) }), e, { headers: { "cf-connecting-ip": "198.51.100.9" } })).status, 200);
});

test(`the whole service stops at ${TOTAL_LIMIT} a day`, async () => {
  const e = env();
  e.LIMITS.data.set(totalKey(new Date()), String(TOTAL_LIMIT));
  assertRefused(await send(goodReport(), e), 503, REASONS.busy);
  assert.equal(calls.length, 0);
});

test("the limit key is a hash: no IP or client id in it", async () => {
  const key = await limitKey("a1b2c3d4e5f6a7b8c9d0", IP, new Date("2026-12-15T10:00:00Z"));
  assert.match(key, /^limit:2026-12-15:[0-9a-f]{64}$/);
  const nextDay = await limitKey("a1b2c3d4e5f6a7b8c9d0", IP, new Date("2026-12-16T00:00:01Z"));
  assert.notEqual(key.split(":")[2], nextDay.split(":")[2]);
});

test("without the LIMITS binding reports are refused, and the log says so", async () => {
  const e = env();
  delete e.LIMITS;
  assertRefused(await send(goodReport(), e), 503, REASONS.notSetUp);
  assert.equal(calls.length, 0);
  assert.ok(logs.some((l) => l.includes("No LIMITS binding")));
});

test("a broken LIMITS store refuses reports and leaks nothing", async () => {
  const r = await send(goodReport(), env({ LIMITS: new BrokenKV() }));
  assertRefused(r, 503, REASONS.busy);
  assert.equal(calls.length, 0);
  assert.ok(logs.some((l) => l.includes("LIMITS store couldn't be read")));
});

// ---- GitHub down or refusing ----

test("GitHub unreachable", async () => {
  github = () => { throw new TypeError("fetch failed: getaddrinfo ENOTFOUND api.github.com"); };
  const r = await send(goodReport());
  assertRefused(r, 502, REASONS.unreachable);
  assert.ok(!r.text.includes("ENOTFOUND"));
});

const GITHUB_ANSWERS = [
  [401, {}, REASONS.refused],
  [403, {}, REASONS.refused],
  [403, { "x-ratelimit-remaining": "0" }, REASONS.busy],
  [404, {}, REASONS.refused],
  [410, {}, REASONS.refused],
  [422, {}, REASONS.refused],
  [429, {}, REASONS.busy],
  [500, {}, REASONS.unreachable],
  [502, {}, REASONS.unreachable],
  [503, {}, REASONS.unreachable],
  [200, {}, REASONS.refused],
];

for (const [status, headers, reason] of GITHUB_ANSWERS) {
  test(`GitHub answers ${status}${headers["x-ratelimit-remaining"] ? " (rate limited)" : ""}`, async () => {
    github = () => new Response(JSON.stringify({
      message: `Bad credentials for ${TOKEN} from ${IP}`,
      documentation_url: "https://docs.github.com/rest",
    }), { status, headers });
    const r = await send(goodReport());
    assertRefused(r, status === 429 || headers["x-ratelimit-remaining"] ? 503 : 502, reason);
    assertNothingSecret(r);
    assert.ok(logs.some((l) => l.includes(`GitHub answered ${status}`)));
  });
}

// ---- Missing secrets ----

test("missing or empty secrets: not set up yet, nothing sent", async () => {
  const kinds = [
    { GITHUB_TOKEN: undefined }, { REPO: undefined }, { GITHUB_TOKEN: "" }, { GITHUB_TOKEN: "   " },
    { REPO: "" }, { REPO: "no-slash" }, { REPO: "a/b/c" }, { REPO: "../../x/y" },
  ];
  for (const extra of kinds) {
    const r = await send(goodReport(), env(extra));
    assertRefused(r, 503, REASONS.notSetUp);
    assertNothingSecret(r);
  }
  const r = await worker.fetch(post(goodReport()), undefined);
  assert.equal(r.status, 503);
  assert.equal(calls.length, 0);
});

// ---- Nothing secret leaks ----

test("no answer, and no log line, carries the token or the IP", async () => {
  const answers = [];
  answers.push(await send(goodReport()));
  answers.push(await send(goodReport({ summary: "" })));
  answers.push(await send("{bad"));
  github = () => new Response(`token ${TOKEN}`, { status: 401 });
  answers.push(await send(goodReport()));
  github = () => { throw new Error(`failed with ${TOKEN}`); };
  answers.push(await send(goodReport()));
  for (const r of answers) assertNothingSecret(r);
  for (const line of logs) {
    assert.ok(!line.includes(TOKEN) && !line.includes(IP), `a log line carries a secret: ${line}`);
  }
});

test("an unexpected failure is a plain 500 with no details", async () => {
  const e = env();
  Object.defineProperty(e, "GITHUB_TOKEN", { get() { throw new Error(`boom ${TOKEN}`); } });
  const r = await send(goodReport(), e);
  assertRefused(r, 500, REASONS.broken);
  assertNothingSecret(r);
  assert.ok(!r.text.includes("boom"));
});

// ---- Random damage ----

// A small seeded generator, so a failure can be run again exactly.
function generator(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6D2B79F5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function damaged(random, kind) {
  const good = new TextEncoder().encode(JSON.stringify(goodReport({
    log: Array.from({ length: 30 }, (_, i) => `line ${i} C:\\Users\\Someone\\file.txt`),
  })));
  const at = () => Math.floor(random() * good.length);
  const junk = (n) => Uint8Array.from({ length: n }, () => Math.floor(random() * 256));
  switch (kind) {
    case "cut": {
      return good.slice(0, Math.max(0, good.length - 1 - Math.floor(random() * good.length)));
    }
    case "flip": {
      const out = good.slice();
      const n = 1 + Math.floor(random() * 8);
      for (let i = 0; i < n; i++) out[at()] ^= 1 << Math.floor(random() * 8);
      return out;
    }
    case "insert": {
      const i = at();
      const extra = junk(1 + Math.floor(random() * 40));
      const out = new Uint8Array(good.length + extra.length);
      out.set(good.slice(0, i));
      out.set(extra, i);
      out.set(good.slice(i), i + extra.length);
      return out;
    }
    case "junk":
      return junk(Math.floor(random() * 2000));
    case "swap": {
      // The right shape with wrong kinds of values in random fields.
      const report = goodReport();
      const values = [null, 0, -1, 1e308, true, "", "x", [], {}, [1], { a: "b" }, "\u0000", "\uD800"];
      const keys = Object.keys(report);
      const n = 1 + Math.floor(random() * 4);
      for (let i = 0; i < n; i++) report[keys[Math.floor(random() * keys.length)]] = values[Math.floor(random() * values.length)];
      return new TextEncoder().encode(JSON.stringify(report));
    }
    default:
      throw new Error(kind);
  }
}

test("random damage: every answer is clean JSON, never a crash", async () => {
  const kinds = ["cut", "flip", "insert", "junk", "swap"];
  const perKind = Number(process.env.RELAY_DAMAGE_CASES) || 60;   // per kind; raise it for a longer search
  let refused = 0;
  let accepted = 0;
  for (const kind of kinds) {
    for (let i = 0; i < perKind; i++) {
      const seed = kinds.indexOf(kind) * 1000 + i;
      const random = generator(seed);
      const body = damaged(random, kind);
      const r = await send(body);
      const where = `${kind} case ${i} (seed ${seed})`;
      assert.ok(r.json && typeof r.json.ok === "boolean", `${where}: not JSON: ${r.text}`);
      assert.notEqual(r.status, 500, `${where}: an unexpected failure`);
      assertNothingSecret(r);
      if (r.json.ok) {
        assert.equal(r.status, 200, where);
        accepted++;
      } else {
        assert.ok(r.status >= 400 && r.status < 500, `${where}: status ${r.status}`);
        assert.equal(typeof r.json.reason, "string", where);
        assert.ok(r.json.reason.length > 0 && r.json.reason.length < 200, where);
        refused++;
      }
      if (kind === "cut" || kind === "junk") assert.equal(r.json.ok, false, `${where}: a damaged body was filed`);
    }
  }
  assert.equal(refused + accepted, kinds.length * perKind);
  assert.ok(refused >= 200, `only ${refused} refused`);
  // Anything that did get through was cleaned on the way. Damage can break the path itself ("C:\Usens\Someone",
  // "C:\YUsers\Someone"), and then it's no longer a user folder, so only what the guard counts as one is looked for.
  for (const call of calls) {
    const m = call.body.body.match(/(?:^|[\\/:%])Users\\+Someone.{0,4}/im);
    assert.ok(!m, `a user name got through: ${m && JSON.stringify(m[0])}`);
  }
});

test("issueBody is the same shape for the same report", () => {
  const clean = checkReport(goodReport());
  assert.equal(issueBody(clean, "abc"), issueBody(clean, "abc"));
});

test("the README's sample report is accepted, with its user name hidden", async () => {
  const { readFile } = await import("node:fs/promises");
  const sample = await readFile(new URL("../sample-report.json", import.meta.url));
  const r = await send(new Uint8Array(sample));
  assert.equal(r.status, 200, r.text);
  assert.ok(calls[0].body.title.startsWith("7.92: Set-up check"));
  assert.ok(!calls[0].body.body.includes("SampleName"));
  assert.ok(calls[0].body.body.includes("C:\\Users\\<user>\\Documents"));
});
