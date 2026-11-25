# Release and operator notes

This app lives in the openBolle catalog at `apps/carflirt`; nothing is published by these scripts. Commits, deployment and device tests are done by the maintainers.

## Ordered release

1. Review the companion `bolle` diff and run broker/account/security/data tests, the site build, `idf.py build` and `firmware/sim/tests/check.sh`. No database migration script needs manual execution for CarFlirt: broker tables are created lazily, and existing encrypted vault storage is reused. Back up the encrypted database and protect backups with the same access rules as production.
2. Deploy broker plus `foto.py`, `contacten.py`, `ontmoeten.py` and its tzdata dependency, and the Chrome settings site. Keep the gateway's web-page-only security headers: do not add long headers to device API/WebSocket responses. No new public route or secret/environment setting is needed.
3. Publish a matching BolleOS update with app capability 3, five-second opt-in refresh, portrait support and stationary-screen protection. Old clients cannot activate CarFlirt; they receive only the setup placeholder. The coordinator must verify both moving → stationary and stationary → moving on the real device. No Bluetooth changes are involved.
4. (Removed: CarFlirt is an openBolle catalog app, not a separate maker repository.)
5. Import this exact app tree into a reviewed PR at `jolynstudios/openbolle-apps/apps/carflirt`. All three `app.schema.json` copies (broker, docs/platform, openbolle-apps/schema) must match before merging. Run the canonical CI checks and update its generated `winkel.json` using `python3 tools/maak_winkel.py`. A standalone store listing cannot deploy server code: `plugins_auto.sh` only builds accepted catalog code. The automatic deploy's schema compatibility gate correctly refuses the new manifest until the new broker has been deployed.
6. The generated `p-carflirt` container uses no external egress, a read-only filesystem, uid65532, no capabilities, no persistent app volume, and only the internal broker network. Memory limit is 96 MiB: bounded 16,384 RAM presence/consent entries in a spatial grid, maps and image decoding; this limit is a ceiling, not measured usage. Verify actual load before increasing population limits. The app listens on 8080 and uses injected `BROKER_URL=http://plugins:8000`.
7. The catalog's generated `winkel.json` lists the app; there is no separate store.
8. Test with two consenting adult test profiles: share off, opt-in, portrait upload, wave replay/day boundary, unilateral/mutual/expired flirt, rejection, report, driving lock, unlink/uninstall and offline recovery. Use fictional plates/numbers for shared test captures. Announce only after broker, site and firmware are deployed and these checks pass.

## Moderation

From the broker container, the operator can inspect only the count by default:

```sh
python broker.py meldingen carflirt
python broker.py meldingen carflirt --details
```

The explicit details mode shows encrypted-ledger report IDs, pseudonymous reporter/target IDs, reason and time. It never prints settings, photos, phone numbers, plates or locations. Reports block the reported profile immediately for that reporter. Operator follow-up is manual: identify a device only within the restricted admin environment if intervention is necessary, follow the platform's revocation process and document the decision. Do not export reports to public logs. No automated ban or report delivery channel is configured by this app.

## Retention and deletion

Contact consent, safety denials and daily receipts are encrypted in `app_contact` in the broker database. Private settings reuse `instelling_geheim`; only the nickname and booleans are public preferences, and unlink removes those too. No positions are stored in SQLite. `app_wis` is a retry queue carrying only installation, pseudonym and privacy generation; successful delivery removes its row. A late callback cannot delete a newly installed profile with a different installation/generation.

Indexed cleanup processes at most64 due rows per second, outside the settings mutex, and expires temporary encounters, pending requests, notices and daily receipts, and drops report details after 30 days. Connections and minimal block tombstones survive restarts. Unlink/uninstall removes owned data; another participant's opaque denial survives so reinstall cannot force renewed contact. Backups need an explicit bounded retention policy; purging live rows does not purge old encrypted backups. Never enable HTTP-body/request-URL debug logging for this service.

## Reproduce verification and screenshots

```sh
python3 -m pip install -r requirements-dev.txt
./tests/check.sh
BOLLE_REPO=../bolle ./tests/browser.sh
python3 tools/validate.py
python3 ../openbolle-apps/tools/maak_winkel.py .
```

The browser check uses the simulator's existing pinned `playwright-core` and system Chrome, not a downloaded browser. It creates a fresh profile, a localhost-only fixture and a serial stub before page code. It asserts zero serial accesses and zero external requests. The two unconnected/connected screenshots are actual LVGL app screens; the driving screenshot proves a previously visible phone number is hidden without waiting for another server response. All person data is fictional.


## Privacy hardening and network rollout

Location is **device-reported, not attested**. A forged initial fix or plausible travel can still deceive matching.
An impossible jump keeps the old short-lived baseline and starts a separate coordinate-free five-minute quarantine.
Repeated city reports, normal position expiry, settings changes and reinstall cannot clear that quarantine while
this broker/app process stays running. Quarantine is RAM-only and therefore resets on a service restart; the durable
20-distinct-profiles/rolling-hour quota remains. Rate receipts survive an own wipe for at most one hour; own blocks
are erased by own wipe, while another participant's safety denial survives. Sharing-off views are neutral both ways.

Pseudonyms are HMAC-SHA256 with the vault key and app/device domain separation. The indexed `app_persoon` mapping
avoids roster hashing on callbacks. Startup and first registration idempotently rekey pre-release SHA contact rows,
including another person's block. Uninstalled profiles are rekeyed lazily if that device returns. Keep the vault key
with encrypted backups; key rotation requires coordinated ledger re-encryption and identity migration, never merely
changing the key file. Pair presence writes are at most once per minute; queued cleanup reads an indexed due-time
batch, decrypts before writes and uses compare-and-swap updates so it cannot overwrite a concurrent consent change.

The shared `openbolle-plugins` bridge now has ICC=false. Every app instead gets its own internal `app-<id>` bridge
with only that app, the trusted broker and (when granted egress) the trusted Squid proxy. ICC=true on those isolated
bridges is deliberate: it permits callbacks without allowing app-to-app traffic. Fixed addresses use
`172.31.<allocated slot>.{2=broker,3=proxy,10=app}`; generated Squid ACLs use the new app source address.

**Do not deploy by changing only the existing bridge option.** Docker bridge options require network recreation.
In a coordinated maintenance window, pause the apps auto-update timer, back up the database/vault key, generate
and validate the merged compose (`config --quiet`, which does not print secrets), stop/remove only broker, egress
and app containers, then remove their old shared bridge and recreate them using both compose files. Never remove
volumes or use a blanket network prune. Other platform services stay up. Check actual broker→app and app→broker
health/private authentication, app→app denial, per-app egress and then re-enable the timer. Existing app containers
must be recreated onto their private bridges; a normal hot reload is insufficient. The generator preserves allocation
slot numbers and fails on exhaustion. No server change or network recreation was executed during development.

Reproduce isolation transport with disposable local Docker containers:

```sh
python3 -m unittest discover -s ../bolle/platform -p test_plugins_netwerk.py
python3 ../bolle/platform/test_plugins_netwerk.py --docker
```

The Docker check uses actual broker/app images, no published ports, only temporary named networks/containers and
a throwaway vault key; it verifies both permitted directions and both forbidden cross-app directions, then removes
all its containers/networks. It never reads production credentials or touches production containers.
