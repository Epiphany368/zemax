# zemax

Zemax OpticStudio automation workflow with Python, ZOS-API, and ZOSPy.

This repository collects my scripts and notes for turning manual optical design work into a reproducible workflow:

- connect to OpticStudio through Interactive Extension
- build sequential lens models from parameterized prescriptions
- patch glass catalog metadata for CDGM/NHG glasses
- run paraxial ray tracing checks before full optimization
- set optimization variables and merit-function constraints
- export Zemax evaluation results such as layout, MTF, spot diagram, and tolerance analysis

## Why This Repository

The goal is not only to operate Zemax manually, but to make optical design programmable:

```text
design targets
  -> Python / ZOS-API model construction
  -> paraxial sanity check
  -> Zemax optimization
  -> MTF / spot / tolerance evaluation
  -> iterative design update
```

This workflow was developed while working on a low-light night-vision objective design task and is also useful as a bridge toward automated photonic-device simulation workflows such as Lumerical/FDTD-based inverse design.

## Repository Structure

```text
zemax/
├── SKILL.md
├── README.md
├── requirements.txt
├── scripts/
│   ├── build_design2.py
│   ├── fix_radii.py
│   └── paraxial_backsolve.py
├── docs/
│   └── zemax-automation-skill.zh.md
└── assets/
    ├── flow_zemax_automation.mmd
    └── results/
        ├── layout_ttl39_99mm.png
        ├── mtf_curve.png
        ├── spot_diagram.png
        └── q4_tolerance.png
```

## Example Workflow

### 1. Connect to Zemax

```python
import sys; sys.stdout.reconfigure(encoding="utf-8")
import zospy as zp

ZEMAX = r"D:\Program Files\Ansys Zemax OpticStudio 2022 R2.02"

zos = zp.ZOS(opticstudio_directory=ZEMAX)
oss = zos.connect(mode="extension")
print("Connected")
```

### 2. Build a Lens from a Prescription

[`scripts/build_design2.py`](scripts/build_design2.py) demonstrates:

- aperture, wavelength, and field setup
- parameterized LDE surface construction
- stop-surface assignment
- even-asphere surface setup
- glass-catalog patching after `.zmx` export
- summary output for checking TTL, BFL, and lens prescription

### 3. Run Paraxial Sanity Checks

[`scripts/paraxial_backsolve.py`](scripts/paraxial_backsolve.py) implements a lightweight paraxial ray-tracing check before relying on full Zemax optimization. It estimates whether the scaled prescription can meet target EFL and semi-diameter constraints.

### 4. Optimize and Verify

[`scripts/fix_radii.py`](scripts/fix_radii.py) shows how to:

- release radius variables
- add RMS spot default merit function
- constrain EFL and total track
- run DLS and Hammer optimization
- save and reload a glass-catalog-corrected model

## Results

### Layout

![layout](assets/results/layout_ttl39_99mm.png)

### MTF

![mtf](assets/results/mtf_curve.png)

### Spot Diagram

![spot](assets/results/spot_diagram.png)

### Q4 Tolerance Analysis

![tolerance](assets/results/q4_tolerance.png)

## Notes

Zemax must be opened with **Programming -> Interactive Extension** before running ZOS-API scripts. After a script exits, the Interactive Extension should be closed and reopened before running another script to release the ZOS-API session cleanly.

The scripts are examples from my design workflow and may require path, glass-catalog, and prescription adjustments before reuse on another machine.
