# Zemax / ZOS-API 自动化设计 Skill

## 能力定位

用 Python + ZOS-API / zospy 控制 Zemax，把手工光学设计流程脚本化：

- 自动连接 OpticStudio Interactive Extension
- 参数化写入曲率、厚度、玻璃、孔径、波长、视场
- 批量构建镜头处方并保存 `.zmx`
- 修正玻璃库 `GCAT`，避免非 SCHOTT 玻璃无法识别
- 设置 STOP、非球面和评价函数
- 做近轴追迹校验，检查 EFL / TTL / BFL 等一阶指标
- 运行 DLS / Hammer 优化并导出结果

## 连接模板

```python
import sys; sys.stdout.reconfigure(encoding="utf-8")
import zospy as zp
import os

ZEMAX = r"D:\Program Files\Ansys Zemax OpticStudio 2022 R2.02"
SAVE  = r"D:\ytb zemax"

zos = zp.ZOS(opticstudio_directory=ZEMAX)
oss = zos.connect(mode="extension")
print("Connected")
```

## 自动化建模流程

```text
设计指标输入
  ↓
Python / ZOS-API 自动连接 Zemax
  ↓
参数化建模：曲率 / 厚度 / 玻璃 / 孔径 / 视场
  ↓
近轴追迹校验：EFL / TTL / BFL
  ↓
Zemax 优化：DLS + Hammer + Merit Function
  ↓
结果导出：MTF / Spot / Tolerance
```

## 面试表达

> 我想体现的不是只会操作 Zemax，而是能把光学系统参数化、脚本化，再用程序批量验证指标；这也是后续转到硅光器件仿真和逆向设计时最容易迁移的一部分能力。
