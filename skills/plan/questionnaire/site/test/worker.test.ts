import { Database } from "bun:sqlite";
import { beforeEach, expect, test } from "bun:test";
import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { sample } from "./sample.ts";
import type { Saved } from "#page/types.ts";
import worker from "#worker/index.ts";
import type { Env } from "#worker/index.ts";

const TOKEN = "secret-token-for-the-tests";
const MIGRATIONS = path.join(import.meta.dir, "../migrations");

let env: Env;

/** D1 over in-memory SQLite, built from the real migrations. */
function fakeD1(): Env["DB"] {
  const db = new Database(":memory:");

  for (const file of readdirSync(MIGRATIONS).toSorted()) db.run(readFileSync(path.join(MIGRATIONS, file), "utf8"));
  db.run("INSERT INTO questionnaires (token, repo, slug, title, recipient) VALUES (?, 'r', 's', 't', 'Sam')", [TOKEN]);
  type Statement = ReturnType<Env["DB"]["prepare"]>;

  const prepare = (sql: string, values: (string | null)[] = []): Statement => ({
    bind: (...next) => prepare(sql, next),
    first: async <T>() => db.query(sql).get(...values) as T | null,
    all: async <T>() => ({ results: db.query(sql).all(...values) as T[] }),
    run: async () => db.query(sql).run(...values),
  });

  return { prepare: (sql) => prepare(sql) };
}

beforeEach(() => {
  const content = new Map([
    [`${TOKEN}/questionnaire.json`, JSON.stringify(sample)],
    [`${TOKEN}/img/shot.png`, "png bytes"],
    [`${TOKEN}/img/shot.svg`, "<svg onload='alert(1)'/>"],
  ]);

  const get = async (key: string, type: string) => {
    const text = content.get(key);

    if (text === undefined) return null;

    return type === "json" ? JSON.parse(text) : new Response(text).body;
  };

  // SAFETY: `get` answers both of the overloads that the Worker calls.
  env = { DB: fakeD1(), CONTENT: { get: get as Env["CONTENT"]["get"] } };
});

const get = (url: string) => worker.fetch(new Request(`https://x.test${url}`), env);

const put = (url: string, body: unknown) =>
  worker.fetch(new Request(`https://x.test/q/${TOKEN}/${url}`, { method: "PUT", body: JSON.stringify(body) }), env);

const saved = async () => (await (await get(`/q/${TOKEN}/answers`)).json()) as Saved;

test("a secret link opens the page and keeps its URL away from other sites", async () => {
  const response = await get(`/q/${TOKEN}`);
  expect(response.status).toBe(200);
  expect(response.headers.get("referrer-policy")).toBe("no-referrer");
  expect(response.headers.get("x-robots-tag")).toContain("noindex");
});

test.each(["/", "/q/", "/q/wrong-token-of-a-valid-length", "/q/wrong-token-of-a-valid-length/questionnaire"])(
  "%s gets 404",
  async (url) => expect((await get(url)).status).toBe(404),
);

test("an answer saves, and a later note keeps its value", async () => {
  await put("answers/first", { value: "The chart" });
  await put("answers/first", { note: "Before March" });
  expect((await saved()).answers["first"]).toMatchObject({ value: "The chart", note: "Before March" });
});

test("a cleared answer reads back as null", async () => {
  await put("answers/first", { value: "The chart" });
  await put("answers/first", { value: null });
  expect((await saved()).answers["first"]?.value).toBeNull();
});

test("done can be marked and undone", async () => {
  await put("done", { done: true });
  expect((await saved()).doneAt).toBeString();
  await put("done", { done: false });
  expect((await saved()).doneAt).toBeNull();
});

test.each([
  ["answers/unknown", { value: "x" }, 404],
  ["answers/first", {}, 400],
  ["answers/first", { value: { nested: true } }, 400],
  ["answers/first", { value: "x".repeat(20_001) }, 400],
  ["done", { done: "yes" }, 400],
])("PUT %s with a bad body is refused", async (url, body, status) => {
  expect((await put(url, body)).status).toBe(status);
  expect(await saved()).toEqual({ answers: {}, doneAt: null });
});

test("images are served, except SVG, which could run scripts", async () => {
  expect((await get(`/q/${TOKEN}/img/shot.png`)).headers.get("content-type")).toBe("image/png");
  expect((await get(`/q/${TOKEN}/img/shot.svg`)).status).toBe(404);
});

test("a body without Content-Length stops being read once it is too long", async () => {
  let chunksRead = 0;

  const body = new ReadableStream<Uint8Array>({
    pull(controller) {
      chunksRead += 1;
      controller.enqueue(new Uint8Array(10_000).fill(97));

      if (chunksRead === 100) controller.close();
    },
  });

  const request = new Request(`https://x.test/q/${TOKEN}/answers/first`, { method: "PUT", body });
  expect((await worker.fetch(request, env)).status).toBe(400);
  expect(chunksRead).toBeLessThan(10);
});
