# Submitting an app

1. **One app per pull request**, in `apps/<id>/`. The `id` never changes.
2. `auteur.github` in `app.yaml` must be your GitHub name (or you are in `CODEOWNERS` for that app).
3. The automatic check must pass: schema, rules and the contract (`tools/list` equals the tools in the manifest).
   Run it yourself first, in your app's folder:
   ```
   npx github:jolynstudios/openbolle-apps controleer
   npx github:jolynstudios/openbolle-apps controleer --contract
   npx github:jolynstudios/openbolle-apps dev          # try it in the browser (add --bolle for your own Bolle over USB, in debug mode)
   ```
   Start a new app with `npx github:jolynstudios/openbolle-apps nieuw <id> [--taal python|typescript]`.
   Python and TypeScript are both fine; set `runtime.taal` to `python` or `node`. With TypeScript the Dockerfile builds
   with `tsc` and runs only `node` (no `npm` at start, no dependencies needed).
4. **Review** looks mainly at:
   - rights: no more than needed; `locatie:precies` and every host in `netwerk.uitgaand` only with a clear reason;
   - tool descriptions: they say when to use the tool and when not, in Dutch (Bolle speaks Dutch for now), and contain
     **no hidden instructions** to the language model (that is always rejected);
   - `bevestigen: true` on everything with consequences in the real world;
   - privacy: `privacy` matches what the code does; no user data in logs;
   - no secrets in the code (users' API keys go through settings of type `geheim`, or OAuth through the broker).
5. Add two screens of your app under `presentatie.afbeeldingen` (PNG, 466 × 466), with a one-line caption each. The
   [simulator](https://bolle.redlinewars.online/simulator) is the easiest way to make them.
6. Write the README of your app in English. A user manual for the openBolle site can be in Dutch
   (`presentatie.documentatie`).
7. An update that **adds** rights or hosts only becomes active after users give permission again.
8. After merging, the app goes live within minutes, once the check on `main` has passed.

## Accessory apps and other stores

Pull requests to this repo are for **apps** that run on the openBolle platform: code, reviewed before it goes live.

An **accessory app** (a signed profile that runs on Bolle itself) does not go through this repo. You publish it in
your own store, signed with your own key: see *Accessory apps* and *Your own store* in the [README](README.md).
Give your repo the topic `openbolle-plugin` (the site still searches for that one; `openbolle-app` is fine to add too)
and it shows up on the openBolle site.

A question or an idea? Open an issue.
