import { expect, test } from "bun:test";
import { parseRoute } from "./route";

test("parseRoute reads skill pages, the map and falls back to the overview", () => {
  expect(parseRoute("#/skill/review-pr")).toEqual({ page: "skill", name: "review-pr" });
  expect(parseRoute("#/map")).toEqual({ page: "map" });
  expect(parseRoute("")).toEqual({ page: "overview" });
  expect(parseRoute("#/nope")).toEqual({ page: "overview" });
});
