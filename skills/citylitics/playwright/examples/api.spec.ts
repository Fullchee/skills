// Worked API-only example (DEV-4784, PR #4085): the new GET /api/target_reports/lists/radar/?team_id=<id>,
// observed as the response DRF's browsable API renders. Model specs for diffs with no frontend change on it.
import { test, expect } from "@playwright/test";

import { USERS, apiShot, djangoJson, loginAs } from "../support.ts";
import type { Role, Scene } from "../support.ts";

test.use({ trace: "on" });
test.describe.configure({ mode: "default" }); // sequential: tests share local DB rows

const ENDPOINT = "/api/target_reports/lists/radar/";
const VIEW = "app/target_reports/features/lists/views.py";
const PATHS = [VIEW, "app/target_reports/features/lists/services/radar.py"];
const FROM = "no UI caller yet (the Team Radar \"Me\" view will use it); the test opens the URL directly";
const who = (role: Role) => `${role} (${USERS[role].email})`;

const SCENES = {
    existing: {
        key: "4a-existing-list",
        title: "Scenario 4: returns the requester's existing Radar List id for the team",
        steps: [`Log in as ${who("user")}`, `Go to ${ENDPOINT}?team_id=${USERS.user.teamId}`, "See list_id equal the user's Radar List id"],
        api: { who: who("user"), call: `GET ${ENDPOINT}?team_id=${USERS.user.teamId}`, from: FROM },
        paths: PATHS,
        lines: [{ path: VIEW, line: 110 }],
        before: "No such endpoint",
        after: "200 with the user's existing Radar List id",
    },
    refused: {
        key: "4c-refused-other-team",
        title: "Scenario 4: refuses a team the user is not on with 403",
        steps: [`Log in as ${who("user")}`, `Go to ${ENDPOINT}?team_id=${USERS.staff.teamId}`, "See 403 and no Radar List created"],
        api: { who: who("user"), call: `GET ${ENDPOINT}?team_id=${USERS.staff.teamId}`, from: FROM },
        paths: PATHS,
        lines: [{ path: VIEW, line: 106 }],
        before: "No such endpoint",
        after: "403: You cannot view another team's lists.",
    },
} satisfies Record<string, Scene>;

const radarListIds = (teamId: number) =>
    djangoJson<number[]>(`
import json
from target_reports.features.lists.models import List
print(json.dumps(list(List.objects.filter(user__email="${USERS.user.email}", team_id=${teamId}, name="Radar List").values_list("id", flat=True))))
`);

test("Scenario 4: returns the requester's existing Radar List id for the team", async ({ page }) => {
    const before = radarListIds(USERS.user.teamId);
    expect(before).toHaveLength(1);
    await loginAs(page, "user");

    const response = await apiShot(page, `${ENDPOINT}?team_id=${USERS.user.teamId}`, SCENES.existing);

    expect(response.status()).toBe(200);
    expect(await response.json()).toEqual({ list_id: before[0] });
});

test("Scenario 4: refuses a team the user is not on with 403", async ({ page }) => {
    await loginAs(page, "user");

    const response = await apiShot(page, `${ENDPOINT}?team_id=${USERS.staff.teamId}`, SCENES.refused);

    expect(response.status()).toBe(403);
    expect(await response.json()).toEqual({ detail: "You cannot view another team's lists." });
    expect(radarListIds(USERS.staff.teamId)).toEqual([]);
});
