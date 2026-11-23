# Tesla

Shows on Bolle how full your Tesla is, how far it will go, whether it is charging and whether it is locked. Put the tile
on your home screen, or ask: *"Hey Bolle, hoe vol is mijn Tesla?"*

The user manual (Dutch), with the steps to connect your car, is in [handleiding.md](handleiding.md); the openBolle site
shows it as the plugin's page.

## How it works

- You use **your own app at Tesla**. Tesla asks that of everyone who wants to read a car's data. You create it once,
  for free. openBolle makes the connection possible but pays nothing and never sees your password.
- **Cost:** Tesla charges per request and gives you $10 of free credit each month. The plugin makes at most 3000
  requests a month (about $6), so it stays within that credit.
- **Frugal:** the tile checks at most once every 20 minutes. A sleeping Tesla is never woken by itself; Bolle asks first.
- **Privacy:** the plugin reads no location. Your Client ID, your Secret and the access to your car are stored encrypted
  with your Bolle, and deleted when you remove the plugin.

## For plugin builders

Written in TypeScript with the SDK in `sdk/typescript`. It is the example of a plugin where each user brings their own
OAuth client (settings of type `geheim`), and of a tile with a meter.
