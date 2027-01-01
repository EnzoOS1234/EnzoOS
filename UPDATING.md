# Shipping an EnzoOS update without rebuilding the ISO

## One-time setup
1. Upload every file in this folder to the top level of the repo (replace the old ones).
2. Publish a new GitHub release with a new tag, e.g. `v2.1`. Don't tick "pre-release".
3. Rebuild the ISO one last time so it has the new commands:
   - copy `enzoos-update` and `enzoos-install` to `airootfs/usr/local/bin/`
   - copy the four `.py` files to `airootfs/root/`
   - add these lines inside `file_permissions=( ... )` in `profiledef.sh`.
     Without them the commands aren't executable:

         ["/usr/local/bin/enzoos-update"]="0:0:755"
         ["/usr/local/bin/enzoos-install"]="0:0:755"

## Every update after that
1. Edit the files and push them.
2. Publish a release with a new tag (`v2.2`, `v2.3`, ...).

Pushing to main does nothing for users until you publish a release, so half-finished code never reaches them.
Keep all six files in the repo: the updater refuses a release if one is missing.

## Using it
- "Install EnzoOS" icon: gets the newest installer first, or uses the built-in one if offline.
- `enzoos-update`: updates an installed system.
- `enzoos-update --rollback`: goes back one version.

## Existing v2.0 ISOs and installs
Their updater is broken, so run this once after publishing the release:

    curl -fsSL https://raw.githubusercontent.com/EnzoOS1234/EnzoOS/main/enzoos-update -o /tmp/eu && sudo bash /tmp/eu

On the live ISO, then run `enzoos-install`.

## What still needs something else
- Arch packages on an installed system: `sudo pacman -Syu`
- Kernel, boot menu, systemd services or packages on the live USB: rebuild the ISO
