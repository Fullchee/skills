---
name: update-review-pr
description: Turn a review lesson from the current conversation into a rule in the `review-pr` skill (code-style.md or a repos/ file), so future reviews flag it. Use when asked to update, teach or improve `/review-pr`, or when told "the review should have flagged this".
user-invocable: true
argument-hint: "[what review-pr should flag]"
metadata:
  scope: user
---

# Update review-pr

Add a rule to `review-pr` so it flags what it missed. The skill lives at `/Users/fullchee/personal-projects/skills/skills/citylitics/review-pr/`.

## Steps

1. **Find the lesson.** Use the argument, else the code or feedback the user just discussed. State it in one sentence. Unclear: ask.
2. **Pick the file.** A rule for every repo goes in `code-style.md`. A rule for one repo goes in `repos/<repo-name>.md`. Read the file first.
3. **Check for a duplicate.** A rule that already covers it: sharpen that rule instead of adding a new one.
4. **Write the rule.** Put it in the matching section. Follow the file's style:
   - One bullet, imperative, active voice.
   - Name the signs a reviewer can see in a diff.
   - Say what the fix looks like.
   - Do not name the PR, ticket or files that prompted it.
5. **Update the README row** in `/Users/fullchee/personal-projects/skills/README.md` only if the skill's behavior changed.
6. **Commit and push** in `/Users/fullchee/personal-projects/skills` with a conventional commit (`docs(review-pr): ...`). Stage only the files you changed.
7. **Report** the rule text and the file it went in.
