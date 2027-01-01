# A20-OLinuXino-MICRO case — PRINT & ASSEMBLY

A 3D-printed case for the Olimex A20-OLinuXino-MICRO (the board this player
image runs on). State: **D34 (2026-12-26), ready for the first print.** The
STLs here were built parametrically (Python + trimesh) against a stream of
caliper/ruler measurements and cross-checked against Olimex board photos and
the official dimension plot; 9/9 numeric gates verified.

## Files (this directory)

| File | What | Print orientation |
|---|---|---|
| `a20_case_tray.stl` | Bottom tray: floor, walls, 4 standoffs, connector windows (audio jacks = ⌀8 circles, barrel = full-height rect), 8 actuator slots, 4 snap fingers + inside drill outlines/dots | as-modeled (open side up) |
| `a20_case_lid.stl` | Lid: plate + segmented skirt + 4 clip indentations, 8 engraved labels, 6 vents — **no holes** | **TOP-DOWN** (top face on the bed → labels print as clean recesses) |
| `a20_case_pushpins.stl` | 8 top-hat push pins | **crown-down** (flat crown on the bed) |

## Print settings (recommendation)

- Material: PLA or PETG. Layer 0.2 mm, 3 perimeters, 4 top/bottom.
- Infill: 15–25 % gyroid (walls and standoffs are solid by perimeter count anyway).
- **No supports** — every opening is a vertical wall cut; the lid prints top-down
  so the skirt is vertical and the labels are bridgeless.
- Brim only if your bed adhesion wants it; nothing else needs it.

## Assembly order (important)

1. **Tray on the bench.**
2. **Pins first** — insert the 8 push pins from INSIDE the case, tip first
   through the wall slots (they click past the ⌀5.4 mouth; the 7.2 mm brim
   stops on the wall inner face). Crown protrudes ~2.5 mm outside.
3. **PCB drops in** — insert at an ANGLE: comms edge (RJ45 end) first, then
   rotate down; each switch stem (1 mm proud of the board edge) lands on
   its pin stub. The switch's own spring holds the pin there.
4. **Lid snaps on** — 4 snap fingers click into the skirt indentations
   (insertion ~5–10 N total, release by prying the lid).

## Screws

4× M3×6 pan head, self-tapped into the standoff pilots (⌀2.5 × 5 deep).
Screw from the TOP, through the board, head bears on the PCB.

## Buttons (top row, from the RJ45 end — PCB name → case function)

`ENTER→PLAY · ESC→STOP · HOME→PREV · SEARCH→NEXT · MENU→MUTE ·
VOL−→VOL− · VOL+→VOL+ · PWR→PWR`

RESET (14 mm) and RECOVERY (35 mm) on the opposite edge: access is BLANKED —
no wall holes. The wall's inside face carries a dashed 8×5 outline plus a
centre dot at each switch; if you ever want press-through access, drill
⌀5.4 at a dot (from inside the case).

## Known tunables (first-fit calibrations)

- Window positions/sizes: ±0.8 mm from photo estimates — first print calibrates.
- Actuator slot z (5.0) and the pin stub (0.3 rest): if a pin feels too tight or
  too loose on its switch, adjust the stub (0.1 steps) and reprint pins only.
- microSD slot center (y 74.05) — check card alignment at first fit.
- Snap clip force: thinner clip fingers for a lighter click.
- Jack circle fit (⌀8 on the 3.5 mm plug) — should be snug but free.
