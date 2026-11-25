# CarFlirt for Bolle

An opt-in, adults-only nearby encounter app. It uses the openBolle broker and Bolle's existing app screens. It does not change the Bluetooth identity or pairing stack.

**Release candidate, not deployed.** This app needs the accompanying broker, photo settings and app-screen capability 3 changes. Older BolleOS clients fail closed. Publishing this repository alone does not enable the service.

## Contact rules

- Off until configured in Chrome → openBolle → **Instellen**, with explicit 18+ confirmation.
- Sharing on means nearby participants can see your photo, nickname and separately entered plate **before** flirting. Use a nickname, never a real name. Sharing off means a neutral profile and **Zwaai** only, in both directions: you cannot see others’ photo, plate or nickname either.
- New encounters are capped at20 profiles per rolling hour. An impossible location jump locks that profile out of matching for five minutes; another report or reinstall does not clear the lockout. A wave is allowed once per profile per Dutch calendar day. A new day allows another wave. Discovery notifications are also limited to one per profile per day.
- **Flirt** only exchanges numbers when both people independently press it within five minutes. One-sided or expired requests disclose nothing, and cannot nag the same profile again that day.
- **Afwijzen**, **Blokkeer**, **Meld misbruik** and disconnect hide both profiles permanently. There is no override or new request after rejection. Connected profiles stay connected without more wave/flirt prompts, until either side withdraws consent or disconnects.
- While driving, only a short generic notification is allowed. No tapping, identities, portraits, spoken private data or phone numbers. A cached stationary screen is replaced when motion starts; the broker independently rejects actions with 409.

These are profile/device rules, not verified human identity. Reinstalling on the same device does not bypass someone else's block; a different physical device cannot be reliably recognised as the same human.

## Privacy and safety

Matching is server-side, roughly 150 m, using positions rounded to about 100 m, heading (within 60°) and road identifier when known. Location is device-reported and **not attested**: a forged initial position or a plausible sequence cannot be proved genuine. The limits reduce abuse; they do not verify physical proximity. Positions expire after 20 seconds **in RAM only**; headings are required when moving. The app polls every five seconds while enabled. Wi-Fi/hotspot and recent GPS are needed. No map, precise location, distance, real name, route history or other device identifier is shown to another participant. Parallel roads and GPS errors can still produce inaccurate matches; this is not an identity, age, road or GPS attestation service.

A verified encounter reference without coordinates lasts 15 minutes so you can stop safely before responding. Only pseudonyms and consent metadata are cached in app RAM for at most 120 seconds; photos, plates, nicknames and numbers are resolved from the broker on demand. The phone, separate CarFlirt plate and one 96 px JPEG are encrypted in the broker vault. EXIF/ICC metadata is stripped by browser and server; stored JPEG payloads are limited to 8 KiB. Opaque owner-bound portrait references expire after 30 seconds and every fetch checks current consent. Portraits and personal screens stay in RAM on Bolle, never NVS.

The encrypted contact ledger retains daily anti-nag receipts for one Dutch day, pending votes for five minutes, temporary encounters for 15 minutes, connections until withdrawal/deletion, and reports for 30 days (cleanup runs every minute). Reports include opaque profile identifiers, a generic reason and time; not phone numbers, photos or locations. There is no automatic moderator or automatic email. The platform operator must inspect and handle reports; see [deployment](docs/release.md).

**Ontkoppelen** or uninstall deletes your settings, photo, nickname, phone, plate and connections, and queues a retried app RAM-erasure callback. A block belonging to another participant retains only an opaque denial so deleting/reinstalling cannot cancel their rejection. No contact profile or identity remains in that denial. Encrypted database backups have their own operator retention policy; deletion is not a promise to erase every historical backup immediately. A number already seen by a mutual match cannot be made unknown again.

Limits: 3 waves/minute, 10 waves/day total, 1 wave/profile/day; 5 new flirt profiles/day and 1 request/profile/day; 3 reports/day; 100 contact pairs per profile. Active position/profile maps and HTTP connections are bounded. No external egress, credentials or position logging. The only unauthenticated app outputs are health/tools metadata and a static setup placeholder; all active profile operations require a live broker callback.

## Run checks

```sh
python3 -m pip install -r requirements-dev.txt
./tests/check.sh
```

Pure app tests run without a Bolle checkout. For complete broker and real browser/WASM checks, keep `../bolle` and `../openbolle-apps` beside this checkout (or set `BOLLE_REPO`). Install the existing simulator test dependencies with `npm ci --prefix ../bolle/firmware/sim/tests`. Run `./tests/browser.sh` for Chrome settings, photo upload, unlink, actual app-screen screenshots and driving transition checks. It uses the already installed system Chrome, a temporary profile and localhost only; no browser download, no USB, and a throwing serial stub with an asserted access count of zero.

Screenshots in `afbeeldingen/` are generated by that check from actual CarFlirt blocks in the compiled BolleOS simulator. The illustrated portrait, `TestVos`, `DEMO01` and `0600000000` are fictional test fixtures.

## Publish

See [release and operator checklist](docs/release.md). Code is MIT licensed. No accounts, passwords, keys or server addresses need to be committed to publish the app.

Own wipe removes your own blocks too. Other participants’ safety denials remain. An encrypted, profile-free encounter-rate receipt survives wipe for at most one hour to prevent quota resets. RAM discovery uses a200m Earth-coordinate grid and up to16,384 presence entries, not a512-user global rejection.
