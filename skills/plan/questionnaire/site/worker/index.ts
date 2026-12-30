import type { Answer, AnswerPatch, Answers, Questionnaire, Saved } from "#page/types.ts";

/** The parts of D1 and KV this Worker uses, so tests can supply both. */
type Statement = {
  bind: (...values: (string | null)[]) => Statement;
  first: <T>() => Promise<T | null>;
  all: <T>() => Promise<{ results: T[] }>;
  run: () => Promise<unknown>;
};

export type Env = {
  DB: { prepare: (sql: string) => Statement };
  CONTENT: {
    get: ((key: string, type: "json") => Promise<unknown>) &
      ((key: string, type: "stream") => Promise<ReadableStream | null>);
  };
};

type AnswerRow = { question_id: string; value: string; note: string; at: string };

const MAX_BODY = 20_000;

// SVG is left out: opened directly, it can run scripts on this origin.
const IMAGE_TYPES: Record<string, string> = {
  png: "image/png",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  webp: "image/webp",
  gif: "image/gif",
};

const PAGE = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Questionnaire</title>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,500;6..72,600&family=IBM+Plex+Mono:wght@400;500&family=Inter:wght@400;500;600&display=swap">
<link rel="stylesheet" href="/main.css">
</head>
<body>
<div id="root"></div>
<script src="/main.js" type="module"></script>
</body>
</html>`;

const HEADERS = {
  "cache-control": "no-store",
  // The URL is the password, so it must not reach other sites or search engines.
  "referrer-policy": "no-referrer",
  "x-robots-tag": "noindex, nofollow",
  "x-content-type-options": "nosniff",
  "content-security-policy": [
    "default-src 'none'",
    "script-src 'self'",
    "style-src 'self' https://fonts.googleapis.com",
    "font-src https://fonts.gstatic.com",
    "img-src 'self'",
    "connect-src 'self'",
    "base-uri 'none'",
    "form-action 'none'",
    "frame-ancestors 'none'",
  ].join("; "),
};

const json = (body: unknown, status = 200) => Response.json(body, { status, headers: HEADERS });

const notFound = () =>
  new Response("This link does not work. Ask the person who sent it for a new one.", { status: 404, headers: HEADERS });

function readQuestionnaire(env: Env, token: string): Promise<Questionnaire | null> {
  // SAFETY: only `questionnaire.py publish` writes this key, always in the Questionnaire shape.
  return env.CONTENT.get(`${token}/questionnaire.json`, "json") as Promise<Questionnaire | null>;
}

async function readSaved(env: Env, token: string, doneAt: string | null): Promise<Saved> {
  const { results } = await env.DB.prepare("SELECT question_id, value, note, at FROM answers WHERE token = ?")
    .bind(token)
    .all<AnswerRow>();
  const answers: Answers = {};

  for (const { question_id, value, note, at } of results) answers[question_id] = { value: JSON.parse(value), note, at };

  return { answers, doneAt };
}

function isValue(value: unknown): value is Answer["value"] {
  if (Array.isArray(value)) return value.every((item) => typeof item === "string");

  return value === null || typeof value === "string" || typeof value === "number";
}

function isPatch(body: unknown): body is AnswerPatch {
  if (typeof body !== "object" || body === null) return false;
  const hasValue = "value" in body;
  const hasNote = "note" in body;

  return (hasValue || hasNote) && (!hasValue || isValue(body.value)) && (!hasNote || typeof body.note === "string");
}

/** The request's JSON, or undefined when it is too long or malformed. */
async function readBody(request: Request): Promise<unknown> {
  const decoder = new TextDecoder();
  let text = "";

  // A client can omit Content-Length, so only counting while reading keeps a huge body out of memory.
  for await (const chunk of request.body ?? []) {
    text += decoder.decode(chunk, { stream: true });

    if (text.length > MAX_BODY) return undefined;
  }

  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}

async function saveAnswer(request: Request, env: Env, token: string, questionId: string): Promise<Response> {
  const patch = await readBody(request);

  if (!isPatch(patch)) return json({ error: "Send a value or a note under 20,000 characters." }, 400);
  const questionnaire = await readQuestionnaire(env, token);
  const isKnown = questionnaire?.sections.some(({ questions }) => questions.some(({ id }) => id === questionId));

  if (!isKnown) return json({ error: "This question is no longer on the page." }, 404);
  const at = new Date().toISOString();
  const value = patch.value === undefined ? null : JSON.stringify(patch.value);
  const note = patch.note ?? null;

  await env.DB.prepare(
    `INSERT INTO answers (token, question_id, value, note, at) VALUES (?1, ?2, coalesce(?3, 'null'), coalesce(?4, ''), ?5)
     ON CONFLICT (token, question_id) DO UPDATE SET value = coalesce(?3, value), note = coalesce(?4, note), at = ?5`,
  )
    .bind(token, questionId, value, note, at)
    .run();

  return json({ at });
}

async function saveDone(request: Request, env: Env, token: string): Promise<Response> {
  const body = await readBody(request);

  if (typeof body !== "object" || body === null || !("done" in body) || typeof body.done !== "boolean") {
    return json({ error: "Send done as true or false." }, 400);
  }

  const doneAt = body.done ? new Date().toISOString() : null;
  await env.DB.prepare("UPDATE questionnaires SET done_at = ? WHERE token = ?").bind(doneAt, token).run();

  return json({ doneAt });
}

async function sendImage(env: Env, token: string, name: string): Promise<Response> {
  const type = IMAGE_TYPES[name.split(".").pop()!.toLowerCase()];
  const image = type ? await env.CONTENT.get(`${token}/img/${name}`, "stream") : null;

  return image ? new Response(image, { headers: { ...HEADERS, "content-type": type! } }) : notFound();
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const match = /^\/q\/([\w-]{20,64})(?:\/(.*))?$/u.exec(new URL(request.url).pathname);

    if (!match) return notFound();
    const [, token = "", path = ""] = match;
    const row = await env.DB.prepare("SELECT done_at FROM questionnaires WHERE token = ?")
      .bind(token)
      .first<{ done_at: string | null }>();

    if (!row) return notFound();
    const answer = /^answers\/([a-z0-9-]+)$/u.exec(path);
    const image = /^img\/([\w.-]+)$/u.exec(path);

    if (request.method === "PUT") {
      if (answer) return saveAnswer(request, env, token, answer[1]!);

      return path === "done" ? saveDone(request, env, token) : notFound();
    }

    if (request.method !== "GET") return new Response(null, { status: 405, headers: HEADERS });

    if (path === "") return new Response(PAGE, { headers: { ...HEADERS, "content-type": "text/html; charset=utf-8" } });

    if (path === "answers") return json(await readSaved(env, token, row.done_at));

    if (image) return sendImage(env, token, image[1]!);

    if (path !== "questionnaire") return notFound();
    const questionnaire = await readQuestionnaire(env, token);

    return questionnaire ? json(questionnaire) : notFound();
  },
};
