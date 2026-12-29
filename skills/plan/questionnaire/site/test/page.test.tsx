import { cleanup, fireEvent, render, screen, waitForElementToBeRemoved } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "bun:test";
import { App } from "#page/App.tsx";
import type { Answers } from "#page/types.ts";
import { sample } from "./sample.ts";

let answers: Answers;
let doneAt: string | null;
let isOffline: boolean;
let puts: { path: string; body: unknown }[];

const AT = "2026-01-02T03:04:05.000Z";

function respond(path: string, init?: RequestInit): unknown {
  if (init?.method !== "PUT") return path === "questionnaire" ? sample : { answers, doneAt };
  puts.push({ path, body: JSON.parse(String(init.body)) });

  return path === "done" ? { doneAt: AT } : { at: AT };
}

beforeEach(() => {
  answers = {};
  doneAt = null;
  isOffline = false;
  puts = [];
  history.replaceState(null, "", "/q/token");

  const fetch = async (url: string, init?: RequestInit) => {
    if (isOffline) throw new TypeError("offline");

    return Response.json(respond(url.replace("/q/token/", ""), init));
  };

  Object.assign(globalThis, { fetch });
});

afterEach(cleanup);

const open = async () => {
  render(<App />);
  await screen.findByRole("heading", { level: 1, name: sample.title });
};

test("a pick is saved", async () => {
  await open();
  fireEvent.click(screen.getByRole("radio", { name: "The chart" }));
  await screen.findByText(/^Saved /u);
  expect(puts).toEqual([{ path: "answers/first", body: { value: "The chart" } }]);
});

test("the page opens at the first question without an answer", async () => {
  answers = { first: { value: "The chart", note: "", at: AT } };
  await open();
  expect(screen.getByRole("textbox", { name: "What do you use today?" })).toBeTruthy();
});

test("text that fails to save stays on screen and goes out on retry", async () => {
  history.replaceState(null, "", "/q/token#why");
  await open();
  const box = screen.getByRole<HTMLTextAreaElement>("textbox");
  isOffline = true;
  fireEvent.focus(box);
  fireEvent.change(box, { target: { value: "A notebook" } });
  fireEvent.blur(box);
  await screen.findByText(/didn't save/u);
  expect(box.value).toBe("A notebook");

  isOffline = false;
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  await waitForElementToBeRemoved(() => screen.queryByText(/didn't save/u));
  expect(puts).toEqual([{ path: "answers/why", body: { value: "A notebook" } }]);
});

test("done is refused while an answer is unsaved", async () => {
  await open();
  isOffline = true;
  fireEvent.click(screen.getByRole("radio", { name: "The chart" }));
  await screen.findByText(/Keep this page open/u);
  fireEvent.click(screen.getByRole("button", { name: "Show all" }));
  fireEvent.click(screen.getByRole("button", { name: "Mark done with 1 open" }));
  await screen.findByText(/then mark done/u);
  expect(screen.queryByText(/^Marked done/u)).toBeNull();
});

test("marking done tells the recipient who sees the answers", async () => {
  history.replaceState(null, "", "/q/token#review");
  await open();
  fireEvent.click(screen.getByRole("button", { name: "Mark done with 2 open" }));
  await screen.findByText(/Alex can see your answers/u);
});

test("a term shows its definition when tapped", async () => {
  await open();
  fireEvent.click(screen.getByRole("button", { name: "widget" }));
  expect(screen.getByText(/A small view/u)).toBeTruthy();
});
