---
name: zemax
description: >-
  General-purpose Zemax OpticStudio ZOS-API Python control. Use when the user asks to script
  Zemax via Python, build/edit lens models from scratch or patent data, manage glass catalogs,
  diagnose ray-trace or connection failures, run sequential-mode analysis, or automate any
  OpticStudio workflow with ZOSPy.
---

# Zemax OpticStudio — ZOS-API via Python

Use this skill to write Python scripts that control Ansys Zemax OpticStudio through ZOSPy +
pythonnet. This skill provides the correct API patterns, known traps, and workflow structure.
System parameters (aperture, wavelengths, fields, glass catalogs) are NEVER hardcoded — always
ask the user before writing a script.

## Environment detection

Before writing any script, detect or ask about the environment. Check if these paths exist:

```
Zemax install:    D:\Program Files\Ansys Zemax OpticStudio 2022 R2.02  (common default)
```

If unsure about the Python interpreter, check what's available. The user's conda env
`D:\conda\envs\gds\python.exe` is known to work. Use `pip install` with
`--index-url https://pypi.org/simple/` — never use conda install for Python packages.

Key packages: `zospy`, `pythonnet`

## Before writing ANY script — gather from the user

Never assume system parameters. Ask the user for every script, unless they've already
specified these in the current conversation:

1. **Output file path** — where to save the .zmx
2. **Aperture** — type (EPD / F/# / FloatByStop / NA) and value
3. **Wavelengths** — each λ in µm and its weight (primary wavelength gets highest weight)
4. **Fields** — type (Angle / Object Height) and Y values (half-FOV in degrees or mm)
5. **Object distance** — Infinity or finite (in mm)
6. **Glass catalogs to use** — names exactly as they appear in the Zemax glass catalog directory (e.g. `NHG202501`, `CDGM-ZEMAX202409`, `SCHOTT`, `PLASTIC2020`). If the user doesn't know, ask them to check `D:\Program Files\Ansys Zemax OpticStudio 2022 R2.02\` for `.AGF` files.
7. **Lens prescription** — either patent data to scale, a table of radii/thicknesses/glasses, or a description of the structure to build
8. **Stop surface position** — which surface number is the aperture stop
9. **Surface types** — any non-standard surfaces (aspheric, binary 2, etc.) and their parameters

If the user provides a patent number with incomplete data, search for the full prescription
before building.

## Connection boilerplate (MUST follow exactly)

Every script that talks to Zemax starts with this pattern. Paths must be confirmed with the
user before writing:

```python
import sys; sys.stdout.reconfigure(encoding='utf-8')
import zospy as zp
import os

ZEMAX = r'<zemax_install_path>'
SAVE  = r'<output_directory>'

zos = zp.ZOS(opticstudio_directory=ZEMAX)
oss = zos.connect(mode='extension')  # MANDATORY
print('Connected')
```

**Iron rules:**
- Always `mode='extension'`. Standalone mode does not work for this setup.
- Zemax must be running with Interactive Extension open (Programming → Interactive Extension).
- After each script exits, the ZOS-API license is NOT automatically released. Tell the user to
  close and reopen Interactive Extension before running another script.
- Use raw strings `r'...'` for all Windows paths (or forward slashes).
- Line 1 `sys.stdout.reconfigure(encoding='utf-8')` prevents GBK encoding crashes on Chinese
  console output.

## Pre-flight checklist (tell the user before running)

1. Open Zemax OpticStudio
2. Programming → Interactive Extension (should show "Waiting for connection...")
3. Confirm the save directory exists
4. Run the script
5. After script finishes: close Interactive Extension, then reopen it before running another script

## Surface/lens operations

Surfaces are 0-indexed: `0 = OBJ`, last = `IMA`.

### Basic properties

```python
s = LDE.GetSurfaceAt(n)
s.Radius = 32.0           # curvature radius; float('inf') or large number = flat
s.Thickness = 4.0         # distance to next surface; float('inf') at OBJ for infinite conjugate
s.Material = 'H-FK61'     # glass name from loaded catalog; '' = air
s.Comment = 'L3 front'    # label visible in Lens Data Editor
s.SemiDiameter = 7.5      # 0 = auto (but auto fails if ray trace hasn't succeeded yet)
```

### Insert/delete surfaces

```python
LDE.InsertNewSurfaceAt(n)    # insert after surface n
LDE.RemoveSurfaceAt(n)       # remove surface n
LDE.NumberOfSurfaces         # total count (read-only)
```

After `oss.new()`, the default layout is `[0=OBJ, 1=STOP, 2=IMA]` — exactly 3 surfaces.

### Setting the STOP

```python
# Clear all existing STOP flags
for i in range(LDE.NumberOfSurfaces):
    s = LDE.GetSurfaceAt(i)
    try:
        if s.IsStop:
            s.IsStop = False
    except:
        pass
# Set the desired stop (surface index, 0-based)
LDE.GetSurfaceAt(stop_index).IsStop = True
```

### Surface type change (e.g. → Even Aspheric)

```python
import clr
clr.AddReference(os.path.join(ZEMAX, 'ZOSAPI_Interfaces.dll'))
import ZOSAPI

target_type = ZOSAPI.Editors.LDE.SurfaceType.EvenAspheric  # or any SurfaceType enum
settings = surface.GetSurfaceTypeSettings(target_type)
surface.ChangeType(settings)
```

### Aspheric coefficients (Even Aspheric)

```python
# Conic constant — direct surface property, NOT under SurfaceData
surface.Conic = -0.3

# Even-order terms — first argument IS the polynomial order (2, 4, 6, 8...), NOT a 1-based index
surface.SurfaceData.SetNthEvenOrderTerm(4, 1.23e-6)    # r^4 coefficient
surface.SurfaceData.SetNthEvenOrderTerm(6, -4.56e-9)   # r^6 coefficient
val = surface.SurfaceData.GetNthEvenOrderTerm(4)        # read back
```

## System parameter setup (ask user for values)

### Aperture

```python
ap = oss.SystemData.Aperture
ap.ApertureType = zp.constants.SystemData.ZemaxApertureType.<type>
ap.ApertureValue = <value>
```

Available types:
- `EntrancePupilDiameter` — value in mm
- `FloatByStopSize` — system F/# determined by stop semi-diameter
- `FNumber` — image-space F/#
- `ObjectSpaceNA` — object-space numerical aperture

### Wavelengths

```python
w = oss.SystemData.Wavelengths
# Edit existing wavelength 1:
w.GetWavelength(1).Wavelength = <value_in_µm>
w.GetWavelength(1).Weight = <weight>
# Add more wavelengths:
w.AddWavelength(<value_in_µm>, <weight>)
```

### Fields

```python
fld = oss.SystemData.Fields
fld.SetFieldType(zp.constants.SystemData.FieldType.<type>)  # Angle or ObjectHeight
# Edit existing field 1:
fld.GetField(1).Y = <value>
# Add more fields:
fld.AddField(<x>, <y>, <weight>)
```

### Object distance

```python
# Infinite conjugate:
LDE.GetSurfaceAt(0).Thickness = float('inf')
# Finite conjugate:
LDE.GetSurfaceAt(0).Thickness = <distance_in_mm>
```

## Glass catalog management

### The GCAT problem

When Zemax saves a .zmx, it writes a `GCAT` line listing which glass catalogs the system
uses. The default is often `GCAT SCHOTT`. If the user's lens uses non-SCHOTT glass
(e.g. NHG, CDGM), the glass names won't resolve — ray tracing fails silently and the
3D Layout appears blank.

### Patching GCAT after save

Every script that calls `oss.save_as()` MUST patch the GCAT line afterward:

```python
oss.save_as(zmx_path)

# Patch GCAT
raw = open(zmx_path, 'rb').read()
txt = raw.decode('utf-16-le')
txt = txt.replace('GCAT SCHOTT \r',
                  'GCAT <catalog1> <catalog2> ...\r')
open(zmx_path, 'wb').write(txt.encode('utf-16-le'))

# Reload with correct catalog
oss.load(zmx_path)
```

The replacement string must be space-separated catalog names exactly matching the .AGF
filenames (without extension). Example: `GCAT NHG202501 CDGM-ZEMAX202409 PLASTIC2020`.

**Always ask the user which catalogs to use.** If they don't know, suggest checking
`<zemax_install>\*.AGF` for available catalog files.

### Validating glass availability

```python
for glass_name in candidate_list:
    s = LDE.GetSurfaceAt(1)
    s.Material = glass_name
    resolved = s.Material
    if resolved == glass_name:
        print(f'  {glass_name}: OK')
    else:
        print(f'  {glass_name}: FAILED → resolved as "{resolved}"')
```

### Common glass catalogs

Files live in the Zemax install directory. Each catalog has a `.AGF` (ASCII) and `.BGF`
(binary) file:

| Catalog | Files | Typical glass prefixes |
|---------|-------|----------------------|
| SCHOTT | SCHOTT.AGF/.BGF | N- (N-BK7, N-SF6, etc.) |
| CDGM | CDGM-ZEMAX202409.AGF/.BGF | H- (H-K9L, H-ZF2, etc.) |
| NHG (新华光) | NHG202501.AGF/.BGF | H- (H-FK61, H-ZLAF68A, etc.) |
| PLASTIC | PLASTIC2020.AGF/.BGF | PMMA, PC, etc. |

## Building models from patent data

### Workflow

1. Gather from user: target EFL, patent prescription, glass catalogs, save path
2. `oss.new()` — clean slate
3. Strip extras: `while LDE.NumberOfSurfaces > 3: LDE.RemoveSurfaceAt(LDE.NumberOfSurfaces-1)`
4. Set aperture, wavelengths, fields (values from user)
5. Set object distance
6. Insert surfaces with `InsertNewSurfaceAt(1)` for each lens face
7. Set STOP at the correct position
8. Populate Radius, Thickness, Material, Comment, SemiDiameter for every face
9. `oss.save_as(zmx_path)`
10. Patch GCAT line with user's catalog list
11. `oss.load(zmx_path)` to reload with correct catalog
12. Print summary table of all surfaces

### Scaling normalized prescriptions

Patents often give data for f=1 (unit focal length). Scale by target EFL:

```python
K = target_efl    # e.g. 16.3 for a 16.3 mm EFL design
r_scaled = r_patent * K
d_scaled = d_patent * K
```

Glass refractive indices and Abbe numbers don't scale — they are material constants.

### SemiDiameter estimation

Patent data rarely includes semi-diameters. Estimate them to prevent blank 3D Layout:

- Front lens(es): ~1.1–1.4 × stop semi-diameter (beam expands for wide-angle)
- Middle lenses: ~stop semi-diameter
- Rear lenses: ~stop semi-diameter to 1.3 × stop semi-diameter
- IMA surface: max image height (half sensor diagonal, if imaging to sensor)

## Known API traps — check before every script

| # | Trap | Wrong | Correct |
|---|------|-------|---------|
| 1 | ChangeType arg | `surface.ChangeType(enum)` | `settings = surface.GetSurfaceTypeSettings(enum); surface.ChangeType(settings)` |
| 2 | GetSurfaceTypeSettings arg | `surface.GetSurfaceTypeSettings(LDE)` | `surface.GetSurfaceTypeSettings(SurfaceType_enum)` |
| 3 | Even Asphere Conic | `surface.SurfaceData.Conic` | `surface.Conic` |
| 4 | Even-order term index | `SetNthEvenOrderTerm(2, v)` for r^4 | `SetNthEvenOrderTerm(4, v)` — parameter IS the order |
| 5 | Connect mode | `connect()` or `mode='standalone'` | `connect(mode='extension')` |
| 6 | 3D Layout blank | SemiDiameter = 0 everywhere | Set manual SemiDiameter on every surface |
| 7 | Glass not resolving | GCAT defaults to SCHOTT | Patch GCAT line after every save |
| 8 | Chinese console output | No encoding setup | `sys.stdout.reconfigure(encoding='utf-8')` at line 1 |
| 9 | Windows paths | `'C:\path\to\file'` | `r'C:\path\to\file'` or `'C:/path/to/file'` |

## Quick analysis operations

```python
oss.Tools.QuickFocus()           # auto-focus: adjust last thickness for best focus
oss.LDE.UpdateAll()              # force LDE recalculation
```

## Common merit function operands (when advising on optimization)

| Operand | Constrains |
|---------|-----------|
| EFFL | Effective focal length |
| TOTR | Total track (surface 1 to IMA) |
| MNCA / MNEA | Minimum center / edge air thickness |
| MNCG / MNEG | Minimum center / edge glass thickness |
| RAID | Real ray angle of incidence (used for CRA control) |
| DIMX | Distortion maximum |
| RELI | Relative illumination |
| MTFA / MTFT / MTFS | MTF (average / tangential / sagittal) at a spatial frequency |
| SPHA / COMA / ASTI / FCUR | Seidel sums (primary aberrations) |
| CONF | Multi-configuration selector |
| TEMP | Temperature for a configuration |
| GPIM | Ghost pupil imaging distance (stray light) |

## When the user says...

- **"connect to Zemax" / "写个脚本连接Zemax"** → Provide the connection boilerplate with placeholder paths, ask for the specific paths.
- **"build this patent into Zemax"** → Ask for: patent data/PDF, target specs (EFL, F/#, etc.), glass catalogs, save path. Then scale + build + GCAT-patch.
- **"create a new lens"** → Ask for: full prescription (radii, thicknesses, glasses), aperture, wavelengths, fields, stop position, catalogs, save path.
- **"edit surface N"** → Connect, modify the surface properties the user specifies, save.
- **"check if these glasses exist"** → Connect, loop, print OK/FAILED per glass.
- **"diagnose blank 3D layout"** → Check: (1) GCAT line vs. glasses used, (2) SemiDiameter values, (3) glass name resolution, (4) aperture/wavelength/field setup.
- **"optimize this lens"** → List relevant operands with the user's targets, advise on variable release order (radii → thicknesses → glasses).

## Script safety rules

1. **Ask before running.** After writing a script, ask the user to confirm. Zemax is a live
   session — a bad script can corrupt unsaved work.
2. **Save before modifying.** If the user has a lens loaded, suggest `oss.save_as()` to a
   new file before making changes.
3. **Remind about license.** After the script finishes, the ZOS-API license is held until
   Interactive Extension is manually closed. Remind the user.
4. **Write scripts to a known directory.** Default to the user's current project directory
   unless they specify otherwise.
