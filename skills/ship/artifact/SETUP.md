# Turn on the login for a private site

Each private repo gets its own Worker, `<repo>-artifacts`. Do this once per Worker, after `publish` has uploaded the empty site.

`publish` needs a Cloudflare login on this machine. If `bunx wrangler whoami` shows no account, ask the user to run `bunx wrangler login`.

In the [Cloudflare dashboard](https://dash.cloudflare.com), or through the user's Chrome:

1. Open **Workers & Pages**, then the `<repo>-artifacts` Worker, then its **Security** tab.
2. Click **Enable access**.
3. Set **Scope** to **All traffic**. The default, **Previews only**, leaves the site open.
4. Under **Authentication policy**, pick **Artifacts - only me**. It allows one email, the user's own.
5. Click **Apply Access**.

Then run `publish` again. It uploads the pages only when an anonymous visit gets the login page.
