"""
build_design2.py — 设计2 9片6群 反远距 → Zemax .zmx
半径用近轴追迹全局缩放修正 (k=0.8404, EFL=16.30mm)
"""
import sys; sys.stdout.reconfigure(encoding='utf-8')
import zospy as zp, clr, os

ZEMAX = r'D:\Program Files\Ansys Zemax OpticStudio 2022 R2.02'
SAVE  = r'D:\ytb zemax'
FNAME = os.path.join(SAVE, 'design2_9elem_corrected.zmx')

zos = zp.ZOS(opticstudio_directory=ZEMAX)
oss = zos.connect(mode='extension')
print('1. Connected')
oss.new(); oss.SystemName = 'Design2_9elem_Corrected'
LDE = oss.LDE

# ===== System params =====
ap = oss.SystemData.Aperture
ap.ApertureType = zp.constants.SystemData.ZemaxApertureType.EntrancePupilDiameter
ap.ApertureValue = 13.58

w = oss.SystemData.Wavelengths
w.GetWavelength(1).Wavelength = 0.48613; w.GetWavelength(1).Weight = 1
w.AddWavelength(0.58756, 2)
w.AddWavelength(0.65627, 1)

fld = oss.SystemData.Fields
fld.SetFieldType(zp.constants.SystemData.FieldType.Angle)
fld.GetField(1).Y = 0.0
fld.AddField(0, 21.0, 1)
fld.AddField(0, 30.0, 1)

LDE.GetSurfaceAt(0).Thickness = float('inf')

# ===== Build surfaces =====
while LDE.NumberOfSurfaces > 3:
    LDE.RemoveSurfaceAt(LDE.NumberOfSurfaces - 1)
for _ in range(15):
    LDE.InsertNewSurfaceAt(1)

# 半径 = 原始截断值 * 0.84036 (近轴缩放匹配EFL=16.3)
prescription = [
    # L1: neg meniscus H-KF6
    ('L1f',         -23.1100,  0.7999, 'H-KF6',      0, False),
    ('L1b',          16.9754,  2.6474, '',            0, False),
    # L2: biconvex H-LAK3
    ('L2f',         -44.9595,  2.0924, 'H-LAK3',     0, False),
    ('L2b',         -24.3706,  0.1000, '',            0, False),
    # STOP
    ('STOP',    float('inf'),  0.1000, '',            0, False),
    # L3+L4+L5: cemented triplet
    ('L3f',          15.5467,  5.0869, 'H-ZLAF69',   0, False),
    ('L4',          -19.4124,  0.7999, 'H-F52',      0, False),
    ('L5',            9.0759,  3.9785, 'H-ZLAF68B',  0, False),
    ('L5b',          83.0280,  4.2341, '',            0, False),
    # L6+L7: cemented doublet
    ('L6f',         -14.6223,  0.7999, 'D-ZF10-25',  0, False),
    ('L7',            7.3397,  5.3111, 'H-ZLAF69',   0, False),
    ('L7b',         -53.0270,  0.1000, '',            0, False),
    # L8: biconvex H-LAK61
    ('L8f',          13.2778,  1.5375, 'H-LAK61',    0, False),
    ('L8b',          17.3115,  2.8947, '',            0, False),
    # L9: double-sided EVEN ASPHERE D-LAF050
    ('L9f (ASPH)',   44.2872,  4.5179, 'D-LAF050',   0, True),
    ('L9b (ASPH)', -132.7776,  4.9999, '',            0, True),
]

asphere_indices = []
for i, (comment, radius, thickness, glass, sd, is_asphere) in enumerate(prescription):
    s = LDE.GetSurfaceAt(i + 1)
    s.Comment = comment
    s.Radius = radius
    s.Thickness = thickness
    if glass:
        s.Material = glass
    # SD=0 → Zemax auto-compute
    if is_asphere:
        asphere_indices.append(i + 1)

LDE.GetSurfaceAt(len(prescription) + 1).Comment = 'CMOS'

# STOP
for i in range(LDE.NumberOfSurfaces):
    try:
        if LDE.GetSurfaceAt(i).IsStop:
            LDE.GetSurfaceAt(i).IsStop = False
    except: pass
LDE.GetSurfaceAt(5).IsStop = True

# ===== Save + GCAT =====
oss.save_as(FNAME)
raw = open(FNAME, 'rb').read()
txt = raw.decode('utf-16-le')
txt = txt.replace('GCAT SCHOTT \r',
                  'GCAT NHG202501 CDGM-ZEMAX202409 PLASTIC2020\r')
open(FNAME, 'wb').write(txt.encode('utf-16-le'))
oss.load(FNAME)
LDE = oss.LDE
print('2. Saved + GCAT patched')

# ===== Asphere setup =====
clr.AddReference(os.path.join(ZEMAX, 'ZOSAPI_Interfaces.dll'))
import ZOSAPI
EA = ZOSAPI.Editors.LDE.SurfaceType.EvenAspheric
for idx in asphere_indices:
    s = LDE.GetSurfaceAt(idx)
    settings = s.GetSurfaceTypeSettings(EA)
    s.ChangeType(settings)
    s.Conic = 0.0
    for order in [4, 6, 8, 10, 12, 14, 16]:
        try: s.SurfaceData.SetNthEvenOrderTerm(order, 0.0)
        except: pass
    print(f'  Surf {idx}: EvenAsphere setup (Conic=0, coeffs=0 placeholder)')

oss.save()

# ===== Summary =====
stop_idx = 5
ttl = sum(LDE.GetSurfaceAt(i).Thickness for i in range(1, LDE.NumberOfSurfaces - 1)
          if LDE.GetSurfaceAt(i).Thickness != float('inf'))
bfl = LDE.GetSurfaceAt(LDE.NumberOfSurfaces - 2).Thickness

print(f'\n{"="*72}')
print(f'  Design2 Corrected — 9elem/6grp Retrofocus')
print(f'  TOTR={ttl:.2f}mm  BFL={bfl:.4f}mm  EPD=13.58mm')
print(f'  Radii globally scaled (k=0.8404) for EFL=16.30mm')
print(f'  SD set to 0 (auto) — Zemax will compute from ray trace')
print(f'{"="*72}')
print(f'{"#":>3s} {"Comment":16s} {"Radius":>12s} {"Thick":>10s} {"Glass":16s}')
print(f'{"-"*3} {"-"*16} {"-"*12} {"-"*10} {"-"*16}')
for i in range(LDE.NumberOfSurfaces):
    s = LDE.GetSurfaceAt(i)
    r = s.Radius; t = s.Thickness
    mat = s.Material if 0 < i < LDE.NumberOfSurfaces - 1 else '-'
    r_s = 'Infinity' if abs(r) > 1e9 else f'{r:.4f}'
    t_s = 'Infinity' if t > 1e9 else f'{t:.4f}'
    mark = ' <STO' if i == stop_idx else ''
    typ  = ' ASPH' if i in asphere_indices else ''
    print(f'{i:3d} {s.Comment+mark:16s} {r_s:>12s} {t_s:>10s} {mat:16s}{typ}')

print(f'{"="*72}')
print(f'File: {FNAME}')
print(f'\n>>> 请在Zemax中检查:')
print(f'    1. Analyze > Ray Fan / Spot Diagram 是否正常')
print(f'    2. Prescription Data 确认 EFL≈16.3mm')
print(f'    3. 非球面系数需从原图补充 (当前全零)')
print(f'    4. 关闭并重开Interactive Extension释放许可')
