"""
fix_radii.py — 用SD值反推并修正Design2中被截断的半径值
策略: 固定厚度+玻璃+SD, 仅优化半径, 目标光线正常追迹
"""
import sys; sys.stdout.reconfigure(encoding='utf-8')
import zospy as zp, clr, os

ZEMAX = r'D:\Program Files\Ansys Zemax OpticStudio 2022 R2.02'
SAVE  = r'D:\ytb zemax'
FNAME_IN  = os.path.join(SAVE, 'design2_9elem_initial.zmx')
FNAME_OUT = os.path.join(SAVE, 'design2_9elem_fixed.zmx')

zos = zp.ZOS(opticstudio_directory=ZEMAX)
oss = zos.connect(mode='extension')
print('1. 已连接')

oss.load(FNAME_IN)
LDE = oss.LDE

# ===== 诊断: 检查各面SD与实际光线 =====
print('\n2. 诊断当前模型...')
print(f'{"面":>3s} {"注释":16s} {"半径":>10s} {"SD":>8s} {"厚度":>8s} {"玻璃":14s}')
print(f'{"-"*3} {"-"*16} {"-"*10} {"-"*8} {"-"*8} {"-"*14}')
for i in range(LDE.NumberOfSurfaces):
    s = LDE.GetSurfaceAt(i)
    r = s.Radius
    t = s.Thickness
    mat = s.Material if 0 < i < LDE.NumberOfSurfaces - 1 else '-'
    sd = s.SemiDiameter
    r_s = 'Inf' if abs(r) > 1e9 else f'{r:.4f}'
    t_s = 'Inf' if t > 1e9 else f'{t:.4f}'
    print(f'{i:3d} {s.Comment:16s} {r_s:>10s} {sd:8.4f} {t_s:>8s} {mat:14s}')

# ===== 设置优化 =====
# 释放所有曲率半径为变量
print('\n3. 设置优化变量与约束...')
clr.AddReference(os.path.join(ZEMAX, 'ZOSAPI_Interfaces.dll'))
import ZOSAPI

variable_surfaces = list(range(1, LDE.NumberOfSurfaces - 1))  # 除OBJ和IMA外
variable_surfaces = [i for i in variable_surfaces if abs(LDE.GetSurfaceAt(i).Radius) < 1e9]  # 排除平面

for i in variable_surfaces:
    s = LDE.GetSurfaceAt(i)
    cell = s.RadiusCell
    sol = cell.CreateSolveType(ZOSAPI.Editors.SolveType.Variable)
    cell.SetSolveData(sol)
print(f'   {len(variable_surfaces)} 个半径设为变量')

# 构建评价函数
MF = oss.MFE

# 清除现有操作数
n_ops = MF.NumberOfOperands
while n_ops > 0:
    MF.RemoveOperandAt(n_ops)
    n_ops -= 1

# 先加默认评价函数 (RMS Spot, 3环6臂, 高斯求积)
MF.AddDefaultMeritFunction(ZOSAPI.Editors.MFE.MeritFunctionSelections.RMS)
print(f'   +默认评价函数 RMS Spot')

# EFL目标
op = MF.AddOperand()
op.ChangeType(ZOSAPI.Editors.MFE.MeritOperandType.EFFL)
op.Target = 16.3
op.Weight = 1000
op.WavelengthNumber = 2
print(f'   +EFFL target=16.3 wt=1000')

# TOTR约束
op = MF.AddOperand()
op.ChangeType(ZOSAPI.Editors.MFE.MeritOperandType.TOTR)
op.Target = 40.0
op.Weight = 100
print(f'   +TOTR target<40 wt=100')

# ===== 运行优化 =====
print('\n4. 运行DLS局部优化...')
local_opt = oss.Tools.OpenLocalOptimization()
local_opt.Cycles = 50
local_opt.RunAndWait()
print('   DLS完成')

print('5. 运行Hammer优化...')
hammer = oss.Tools.OpenHammerOptimization()
hammer.Cycles = 3
hammer.RunAndWait()
print('   Hammer完成')

# ===== 更新SD =====
oss.LDE.UpdateAll()

# ===== 保存 =====
oss.save_as(FNAME_OUT)
raw = open(FNAME_OUT, 'rb').read()
txt = raw.decode('utf-16-le')
txt = txt.replace('GCAT SCHOTT \r',
                  'GCAT NHG202501 CDGM-ZEMAX202409 PLASTIC2020\r')
open(FNAME_OUT, 'wb').write(txt.encode('utf-16-le'))
oss.load(FNAME_OUT)
LDE = oss.LDE

# ===== 打印结果 =====
ttl = sum(LDE.GetSurfaceAt(i).Thickness for i in range(1, LDE.NumberOfSurfaces - 1)
          if LDE.GetSurfaceAt(i).Thickness != float('inf'))
bfl = LDE.GetSurfaceAt(LDE.NumberOfSurfaces - 2).Thickness

print(f'\n{"="*72}')
print(f'  优化完成 — TOTR={ttl:.2f}mm  BFL={bfl:.4f}mm')
print(f'{"="*72}')
print(f'{"面":>3s} {"注释":16s} {"半径(mm)":>14s} {"厚度(mm)":>10s} {"玻璃":16s} {"SD":>8s}')
print(f'{"-"*3} {"-"*16} {"-"*14} {"-"*10} {"-"*16} {"-"*8}')
for i in range(LDE.NumberOfSurfaces):
    s = LDE.GetSurfaceAt(i)
    r = s.Radius; t = s.Thickness
    mat = s.Material if 0 < i < LDE.NumberOfSurfaces - 1 else '-'
    r_s = 'Infinity' if abs(r) > 1e9 else f'{r:.6f}'
    t_s = 'Infinity' if t > 1e9 else f'{t:.4f}'
    print(f'{i:3d} {s.Comment:16s} {r_s:>14s} {t_s:>10s} {mat:16s} {s.SemiDiameter:8.4f}')

print(f'{"="*72}')
print(f'\n文件: {FNAME_OUT}')
