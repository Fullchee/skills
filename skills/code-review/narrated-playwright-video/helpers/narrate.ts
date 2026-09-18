import { Page } from "@playwright/test";
import fs from "fs";

type Cue = { startMs: number; text: string };

export function narrator(startedAt: number, cues: Cue[]) {
    return async (page: Page, text: string) => {
        cues.push({ startMs: Date.now() - startedAt, text });
        await page.waitForTimeout(300); // let the action settle before narrating it
    };
}

export function writeSrt(cues: Cue[], path: string, defaultDurationMs = 2500) {
    const fmt = (ms: number) => new Date(ms).toISOString().substr(11, 12).replace(".", ",");
    const lines = cues
        .map((cue, i) => {
            const end = cues[i + 1] ? cues[i + 1].startMs : cue.startMs + defaultDurationMs;
            return `${i + 1}\n${fmt(cue.startMs)} --> ${fmt(end)}\n${cue.text}\n`;
        })
        .join("\n");
    fs.writeFileSync(path, lines);
}
