# Home Assistant floor plan

[Open the LIMI Lab floor plan](http://127.0.0.1:18783/limi-floorplan/floor-02). The dashboard uses the upstream [ha-floorplan v1.1.5 release](https://github.com/ExperienceLovelace/ha-floorplan/releases/tag/v1.1.5) in the isolated commissioning Home Assistant. It displays the Room 201 fixture lamp and temperature. Room 202 is shown for orientation.

## Sign in and try it

1. Sign in as `limi-fixtures`. From the pilot root, copy the generated lab password to the Mac clipboard using the command below and paste it into Home Assistant. Update the clipboard when you finish.
2. Open [Guest](http://127.0.0.1:18782/hotel/guest), check in to Room 201 and change the lamp. Leave the floor plan open in a second tab. A lamp command must finish with verified device state before counting it as successful.
3. The map consumes Home Assistant’s live state. Put the fixtures back when you finish the walkthrough.

```sh
python3 -c 'import json; from pathlib import Path; print(json.loads(Path(".pilot/commissioning/fixture-credentials.json").read_text())["operator"], end="")' | pbcopy
```

## Start, verify or stop

```sh
bash scripts/commission.sh up
bash scripts/floorplan.sh up
bash scripts/floorplan.sh check
bash scripts/floorplan.sh stop
```

The installer completes the fixture instance’s standard Home Assistant browser onboarding, checks the upstream bundle checksum and registers an administrator-only dashboard. The managed dashboard is defined in [card configuration](../commissioning/floorplan/card.yaml), with [SVG marker IDs](../commissioning/floorplan/floor-02.svg). Rerunning the installer restores the tracked card configuration. It keeps plugin assets and dashboard registration in the existing Home Assistant configuration volume. A separate [Caddy proxy](../commissioning/floorplan/compose.yaml) makes the lab reachable from this Mac on loopback.

The map card only displays state. Guest device actions still use the authorized room capability and verified Home Assistant read-back. Home Assistant administrator sign-in grants access to the synthetic instance itself. Keep those credentials within the lab.

For a property walkthrough, use a facilities-approved drawing and the corresponding entity register. Bind approved read-only markers to confirmed area and entity IDs. The sample SVG lives under Home Assistant’s public static path within the lab. Store real floor drawings in approved protected storage and serve them through an authenticated operator surface.
