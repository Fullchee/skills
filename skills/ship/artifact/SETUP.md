# Set up an artifacts site

Needs [Bun](https://bun.sh), Python 3.12 or later, and a Cloudflare account (the free plan works).

1. Ask the user two things: which folder the site goes in, and who can read it.
   - **private** (default): only people who pass a Cloudflare Access login.
   - **public**: anyone with the link. The home page lists no pages and search engines are told not to index them.
2. Run `bunx wrangler whoami`. If it shows no account, ask the user to run `bunx wrangler login`.
3. Create the site. `<name>` becomes the Worker's name and the start of its URL.

   ```bash
   python3 $SKILL_DIR/scripts/artifact.py setup <folder> --name <name> --visibility private
   ```

   It copies the template, installs packages, starts a git repo and saves the folder in `~/.config/artifacts/site`.
4. Deploy the empty site:

   ```bash
   python3 $SKILL_DIR/scripts/artifact.py publish
   ```

   It prints the URL and saves it in the site's `artifacts.json`.
5. On a private site, turn on Access (below).

## Turn on Access

The user does this in the [Cloudflare dashboard](https://dash.cloudflare.com):

1. Open **Workers & Pages**, then the site's Worker, then its domain settings.
2. Enable **Cloudflare Access** for the `workers.dev` URL.
3. Edit the Access policy so it allows only the right email addresses.

Access is on when a private browser window shows a login page at the site's URL. `publish` makes the same check before every deploy to a private site.

## Change it later

- **Custom domain**: add it to `routes` in `wrangler.jsonc`, set `url` in `artifacts.json`, set `workers_dev` to `false`, and put Access on the new domain too.
- **Private to public**: change `visibility` in `artifacts.json`. Every page already on the site becomes public once Access is off, so list them for the user first.
- **Another machine**: clone the site's repo, run `bun install`, then `python3 $SKILL_DIR/scripts/artifact.py use <folder>`.
