// Worked example (DEV-4896, PR #3960): Radar triggers asserted via the X-Radar-Added
// header + Radar tag. Lives at tests/pr/<TICKET>/<TICKET>.spec.ts when generated.
import { test, expect } from "@playwright/test";
import type { Page, Response } from "@playwright/test";

import {
    API_BASE,
    USERS,
    checkpoint,
    dismissDialogs,
    djangoJson,
    loginAs,
    shoot,
} from "../support.ts";
import type { Scene } from "../support.ts";

test.use({ trace: "on" });
test.describe.configure({ mode: "default" });

const { email, teamId } = USERS.user;

interface RadarAdded {
    count: number;
    opportunity_name: string | null;
    list_id: number;
    team_id: number;
}

interface ResetResult {
    radar_list_id: number;
    names: Record<string, string>;
}

// Clears everything that would make a trigger a no-op: an existing Radar entry, a
// force_remove override (blocks auto-adds), a Like to toggle off, a Completed CRM sync.
function resetOpportunities(opportunityIds: number[]): ResetResult {
    return djangoJson<ResetResult>(`
import json
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
from target_reports.features.lists.models import List, ListEntry, ListMembershipOverride
from target_reports.models import Feedback, Opportunity, SyncToCRM

ids = ${JSON.stringify(opportunityIds)}
user = get_user_model().objects.get(email="${email}")
ct = ContentType.objects.get_for_model(Opportunity)
lists = List.objects.filter(team_id=${teamId}).filter(
    Q(user=user, name="Radar List") | Q(user=None, name__in=["Action List", "Future List"])
)
ListEntry.objects.filter(list__in=lists, content_type=ct, object_id__in=ids).delete()
ListMembershipOverride.objects.filter(list__in=lists, content_type=ct, object_id__in=ids).delete()
Feedback.objects.filter(user=user, team_id=${teamId}, opportunity_id__in=ids).delete()
SyncToCRM.objects.filter(team_id=${teamId}, content_type=ct, object_id__in=ids).delete()
print(json.dumps({
    "radar_list_id": List.objects.get(team_id=${teamId}, user=user, name="Radar List").id,
    "names": {str(o.id): o.name for o in Opportunity.objects.filter(id__in=ids)},
}))
`);
}

function radarAdded(response: Response): RadarAdded | undefined {
    const raw = response.headers()["x-radar-added"];
    return raw ? JSON.parse(raw) : undefined;
}

// Starts waiting before the click so a fast response can't be missed.
async function responseTo(page: Page, path: string, action: () => Promise<void>) {
    const response = page.waitForResponse(
        (r) => r.request().method() === "POST" && r.url().includes(path),
        { timeout: 90_000 }
    );
    await action();
    return response;
}

interface FeedRow {
    id: number;
    opportunity_id: number;
}

async function priorityFeedRows(page: Page): Promise<FeedRow[]> {
    const response = await page.request.get(
        `${API_BASE}/api/target_reports/paginated_table/priority_insights/?team_id=${teamId}&page=1&page_size=10`
    );
    const body: { results: FeedRow[] } = await response.json();
    return body.results;
}

const radarTag = (page: Page) => page.getByText("REX AI", { exact: true });

async function openOpportunity(page: Page, opportunityId: number) {
    await page.goto(`/intfeeds/priority/opportunity/${opportunityId}?team_id=${teamId}`);
    await expect(page.getByRole("button", { name: "Add to List" })).toBeVisible({
        timeout: 30_000,
    });
}

async function toggleList(page: Page, listName: string) {
    await page.getByRole("button", { name: "Add to List" }).click();
    await page.getByRole("checkbox", { name: listName }).click();
    await page.getByRole("button", { name: "OK" }).click();
}

async function openActionsMenuItem(page: Page, item: string) {
    await page.getByRole("button", { name: "Actions" }).hover();
    await page.getByRole("menuitem", { name: item }).click();
}

const LOGIN = `Log in as user (${email})`;
const OPPORTUNITY_PAGE = `/intfeeds/priority/opportunity/<id>?team_id=${teamId}`;
const HEADER = "the X-Radar-Added response header";

// One scene per test: the steps a reviewer repeats by hand, and the request the screenshot is about.
const SCENES = {
    trigger: (name: string, path: string, index: number): Scene => ({
        key: `1${String.fromCharCode(97 + index)}-${name.toLowerCase().replace(/\W+/g, "-")}`,
        title: `Scenario 1: ${name} announces the Radar add and shows the Radar tag`,
        steps: [
            LOGIN,
            "Data: pick the top Priority opportunity that is not on the Radar List",
            `Go to ${OPPORTUNITY_PAGE}`,
            `Do "${name}" on the opportunity`,
            `See ${HEADER} name the opportunity, and the REX AI tag appear without a reload`,
        ],
        api: {
            who: `user (${email})`,
            call: `POST ${path}`,
            from: `the "${name}" control on the opportunity page; the test clicks it in the browser`,
        },
        before: "No X-Radar-Added header; no REX AI tag",
        after: "Header names the opportunity; REX AI tag shown",
    }),
    bulkSync: {
        key: "2-bulk-sync",
        title: "Scenario 2: Bulk sync of N Opportunities announces a count, not a name",
        steps: [
            LOGIN,
            `Go to /intfeeds/priority?team_id=${teamId}`,
            "Tick the checkbox on the first 3 rows",
            'Hover "3 Insights Selected" and click "Sync Opportunities to CRM"',
            'Click "Submit" in the dialog',
            `See ${HEADER} carry count 3 and no opportunity name`,
        ],
        api: {
            who: `user (${email})`,
            call: "POST /api/target_reports/sync_to_crm/",
            from: "the bulk Sync to CRM dialog on the Priority feed; the test clicks Submit in the browser",
        },
        before: "No X-Radar-Added header",
        after: "Header count is 3, opportunity_name is null",
    },
    alreadyOnRadar: {
        key: "6-already-on-radar",
        title: "Scenario 6: Syncing an Opportunity already on the Radar List announces nothing",
        steps: [
            LOGIN,
            `Go to ${OPPORTUNITY_PAGE}`,
            'Click "Like" and see the REX AI tag appear',
            'Hover "Actions", click "Sync Opportunity to CRM", then "Submit"',
            `See no ${HEADER} on the sync response`,
        ],
        api: {
            who: `user (${email})`,
            call: "POST /api/target_reports/sync_to_crm/",
            from: "the Actions menu's Sync to CRM dialog on the opportunity page; the test clicks Submit in the browser",
        },
        before: "REX AI tag, no header",
        after: "REX AI tag, still no header",
    },
    manualToggle: {
        key: "8-manual-toggle",
        title: "Scenario 8: Manually adding or removing via the Radar List checkbox announces nothing",
        steps: [
            LOGIN,
            `Go to ${OPPORTUNITY_PAGE}`,
            'Click "Add to List", tick "Radar List", click "OK"',
            "See the REX AI tag and no X-Radar-Added header",
            "Repeat to untick it; see the tag go and still no header",
        ],
        api: {
            who: `user (${email})`,
            call: "POST /api/target_reports/lists/opportunity/",
            from: "the Add to List popover on the opportunity page; the test clicks OK in the browser",
        },
        before: "Tag toggles, no header",
        after: "Tag toggles, still no header",
    },
} satisfies Record<string, Scene | ((...args: never[]) => Scene)>;

let opportunityId: number;
let opportunityName: string;
let radarListId: number;

test.beforeEach(async ({ page }) => {
    await loginAs(page, "user");
    opportunityId = (await priorityFeedRows(page))[0].opportunity_id;
    const reset = resetOpportunities([opportunityId]);
    opportunityName = reset.names[opportunityId];
    radarListId = reset.radar_list_id;
});

const triggers: { name: string; path: string; perform: (page: Page) => Promise<void> }[] = [
    {
        name: "Like",
        path: "/api/target_reports/feedback/",
        perform: (page) => page.getByTestId("like button not liked").click(),
    },
    {
        name: "Bullseye",
        path: "/api/target_reports/feedback/",
        perform: (page) => page.getByTestId("bullseye button not bullseyed").click(),
    },
    {
        name: "Add to Action List",
        path: "/api/target_reports/lists/opportunity/",
        perform: (page) => toggleList(page, "Action List"),
    },
    {
        name: "Add to Future List",
        path: "/api/target_reports/lists/opportunity/",
        perform: (page) => toggleList(page, "Future List"),
    },
    {
        name: "Sync to CRM",
        path: "/api/target_reports/sync_to_crm/",
        perform: async (page) => {
            await openActionsMenuItem(page, "Sync Opportunity to CRM");
            await page.getByRole("dialog").getByRole("button", { name: "Submit" }).click();
        },
    },
    {
        name: "Share Opportunity",
        path: "/api/target_reports/shared_opportunities/",
        perform: (page) => openActionsMenuItem(page, "Share Opportunity"),
    },
    {
        name: "Generate AI Email",
        path: "/api/target_reports/email_generation_output_form/",
        perform: async (page) => {
            await page.getByRole("button", { name: "AI Assistant" }).click();
            const form = page.getByRole("dialog");
            const contact = form.getByLabel("Select Contact");
            if ((await contact.count()) && !(await contact.inputValue())) {
                await contact.click();
                await page.locator(".ant-select-item-option").first().click();
            }
            for (const [label, value] of [
                [
                    "My company specializes in providing products and services related to",
                    "water main replacement",
                ],
                [
                    "My company has completed similar project(s) in the past such as",
                    "a 2 mile water main replacement",
                ],
            ]) {
                const field = form.getByLabel(label);
                if (!(await field.inputValue())) await field.fill(value);
            }
            await form.getByRole("button", { name: "Generate Email" }).click();
        },
    },
];

test.describe("Scenario 1: Trigger event announces the Opportunity was added to the Radar List", () => {
    for (const [index, trigger] of triggers.entries()) {
        test(`${trigger.name} announces the Radar add and shows the Radar tag`, async ({
            page,
        }) => {
            await openOpportunity(page, opportunityId);
            await expect(radarTag(page)).toHaveCount(0);
            await checkpoint(page, "before: not on Radar");

            const response = await responseTo(page, trigger.path, () =>
                trigger.perform(page)
            );

            expect(response.ok()).toBe(true);
            expect(radarAdded(response)).toEqual({
                count: 1,
                opportunity_name: opportunityName,
                list_id: radarListId,
                team_id: teamId,
            });
            await expect(radarTag(page)).toBeVisible({ timeout: 20_000 });
            await dismissDialogs(page);
            await checkpoint(page, "after: Radar tag without a reload");
            await shoot(page, page.locator("main"), SCENES.trigger(trigger.name, trigger.path, index));
        });
    }
});

test("Scenario 2: Bulk sync of N Opportunities announces a count, not a name", async ({
    page,
}) => {
    const rows = (await priorityFeedRows(page))
        .filter((row, i, all) => all.findIndex((r) => r.opportunity_id === row.opportunity_id) === i)
        .slice(0, 3);
    resetOpportunities(rows.map((row) => row.opportunity_id));

    await page.goto(`/intfeeds/priority?team_id=${teamId}`);
    for (const row of rows) {
        await page
            .getByTestId(`row-selection-row-${row.id}`)
            .getByRole("checkbox")
            .check({ timeout: 30_000 });
    }
    await checkpoint(page, `${rows.length} rows selected`);

    const response = await responseTo(page, "/api/target_reports/sync_to_crm/", async () => {
        await page.getByRole("button", { name: `${rows.length} Insights Selected` }).hover();
        await page.getByRole("menuitem", { name: "Sync Opportunities to CRM" }).click();
        await page.getByRole("dialog").getByRole("button", { name: "Submit" }).click();
    });

    expect(response.ok()).toBe(true);
    expect(radarAdded(response)).toEqual({
        count: rows.length,
        opportunity_name: null,
        list_id: radarListId,
        team_id: teamId,
    });
    await dismissDialogs(page);
    await checkpoint(page, "after bulk sync");
    await shoot(page, page.locator("main"), SCENES.bulkSync);
});

test("Scenario 6: Syncing an Opportunity already on the Radar List announces nothing", async ({
    page,
}) => {
    await openOpportunity(page, opportunityId);
    const like = await responseTo(page, "/api/target_reports/feedback/", () =>
        page.getByTestId("like button not liked").click()
    );
    expect(radarAdded(like)?.count).toBe(1);
    await expect(radarTag(page)).toBeVisible({ timeout: 20_000 });
    await checkpoint(page, "on Radar via Like");

    const sync = await responseTo(page, "/api/target_reports/sync_to_crm/", async () => {
        await openActionsMenuItem(page, "Sync Opportunity to CRM");
        await page.getByRole("dialog").getByRole("button", { name: "Submit" }).click();
    });

    expect(sync.ok()).toBe(true);
    expect(radarAdded(sync)).toBeUndefined();
    await dismissDialogs(page);
    await checkpoint(page, "after sync: still on Radar, nothing announced");
    await shoot(page, page.locator("main"), SCENES.alreadyOnRadar);
});

test("Scenario 8: Manually adding or removing via the Radar List checkbox announces nothing", async ({
    page,
}) => {
    await openOpportunity(page, opportunityId);

    const add = await responseTo(page, "/api/target_reports/lists/opportunity/", () =>
        toggleList(page, "Radar List")
    );
    expect(add.ok()).toBe(true);
    expect(radarAdded(add)).toBeUndefined();
    await expect(radarTag(page)).toBeVisible({ timeout: 20_000 });
    await checkpoint(page, "manually added");

    const remove = await responseTo(page, "/api/target_reports/lists/opportunity/", () =>
        toggleList(page, "Radar List")
    );
    expect(remove.ok()).toBe(true);
    expect(radarAdded(remove)).toBeUndefined();
    await expect(radarTag(page)).toHaveCount(0, { timeout: 20_000 });
    await checkpoint(page, "manually removed");
    await shoot(page, page.locator("main"), SCENES.manualToggle);
});
