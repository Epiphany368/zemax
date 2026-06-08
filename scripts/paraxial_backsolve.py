"""
paraxial_backsolve.py v2 — 保持半径符号不变, 只缩放+微调
策略: 全局缩放匹配EFL → 逐面微调匹配SD
"""
import numpy as np

EPD = 13.58

nd = {
    'H-KF6': 1.5111, 'H-LAK3': 1.6935, 'H-ZLAF69': 1.8061,
    'H-F52': 1.6200, 'H-ZLAF68B': 1.8061, 'D-ZF10-25': 1.6889,
    'H-LAK61': 1.6968, 'D-LAF050': 1.8017,
}

# (name, R_init, thickness, glass, SD)
data = [
    ('OBJ',   0,             1e12,         '',          0),
    ('L1f',  -27.50,         0.7999,       'H-KF6',     9.2873),
    ('L1b',   20.20,         2.6474,       '',          8.4915),
    ('L2f',  -53.50,         2.0924,       'H-LAK3',    8.4865),
    ('L2b',  -29.00,         0.1000,       '',          8.5458),
    ('STOP', float('inf'),   0.1000,       '',          8.3169),
    ('L3f',   18.50,         5.0869,       'H-ZLAF69',  8.9753),
    ('L4',   -23.10,         0.7999,       'H-F52',     8.8602),
    ('L5',    10.80,         3.9785,       'H-ZLAF68B', 7.7695),
    ('L5b',   98.80,         4.2341,       '',          7.4819),
    ('L6f',  -17.40,         0.7999,       'D-ZF10-25', 6.0960),
    ('L7',     8.7340,       5.3111,       'H-ZLAF69',  7.2649),
    ('L7b',  -63.10,         0.1000,       '',          7.3198),
    ('L8f',   15.80,         1.5375,       'H-LAK61',   7.3319),
    ('L8b',   20.60,         2.8947,       '',          7.1198),
    ('L9f',   52.70,         4.5179,       'D-LAF050',  7.1092),
    ('L9b', -158.00,         4.9999,       '',          8.9063),
    ('IMA',   0,             0,            '',          9.4360),
]
NS = len(data)
STOP_IDX = 5

def trace_both(radii):
    """追迹边际光线+30度主光线."""
    ym = np.zeros(NS); um = np.zeros(NS)
    ym[0] = EPD / 2.0; um[0] = 0.0
    n_prev = 1.0
    for i in range(1, NS - 1):
        _, _, t, glass, _ = data[i]
        R = radii[i] if abs(radii[i]) < 1e9 else 1e12
        nc = nd.get(glass, 1.0)
        phi = (nc - n_prev) / R if abs(R) > 1e-10 else 0
        um[i] = (n_prev * um[i-1] - ym[i-1] * phi) / nc
        ym[i] = ym[i-1] + t * um[i]
        n_prev = nc
    ym[-1] = ym[-2]; um[-1] = um[-2]

    # 主光线
    theta = np.tan(np.radians(30))
    yc = np.zeros(NS); uc = np.zeros(NS)

    def yc_at_stop(y0):
        y=y0; u=theta; np_=1.0
        for i in range(1, STOP_IDX+1):
            _,_,t,glass,_ = data[i]
            R=radii[i] if abs(radii[i])<1e9 else 1e12
            nc_=nd.get(glass,1.0)
            phi_=(nc_-np_)/R if abs(R)>1e-10 else 0
            u=(np_*u - y*phi_)/nc_
            y=y+t*u; np_=nc_
        return y

    lo,hi=-100,100
    for _ in range(60):
        mid=(lo+hi)/2
        if yc_at_stop(mid)>0: hi=mid
        else: lo=mid
    y0=(lo+hi)/2

    yc[0]=y0; uc[0]=theta; n_prev=1.0
    for i in range(1,NS-1):
        _,_,t,glass,_=data[i]
        R=radii[i] if abs(radii[i])<1e9 else 1e12
        nc=nd.get(glass,1.0)
        phi=(nc-n_prev)/R if abs(R)>1e-10 else 0
        uc[i]=(n_prev*uc[i-1] - yc[i-1]*phi)/nc
        yc[i]=yc[i-1]+t*uc[i]
        n_prev=nc
    yc[-1]=yc[-2]; uc[-1]=uc[-2]
    return ym,um,yc,uc,y0

def analyze(radii, label):
    ym,um,yc,uc,y0 = trace_both(radii)
    efl = -ym[0]/um[-1] if abs(um[-1])>1e-10 else float('nan')
    print(f'\n--- {label} ---')
    print(f'EFL={efl:.3f}mm  y_marg@IMA={ym[-1]:.4f}  y_ch30@IMA={yc[-1]:.4f}  tgt=9.436')
    print(f'{"#":3s} {"name":12s} {"R":>10s} {"SD":>7s} {"|ym|+|yc|":>10s} {"OK?":>5s}')
    ok_all = True
    for i in range(NS):
        r=radii[i]; sd=data[i][4]
        r_s='Inf' if abs(r)>1e9 else f'{r:.4f}'
        combo=abs(ym[i])+abs(yc[i])
        ok='OK' if i==0 or i==NS-1 or combo<=sd*1.05 else 'X'
        if ok=='X': ok_all=False
        print(f'{i:3d} {data[i][0]:12s} {r_s:>10s} {sd:7.4f} {combo:10.4f} {ok:>5s}')
    return efl, ok_all

# ===== 初始化半径 (保留原始符号) =====
radii_orig = np.array([d[1] for d in data], dtype=float)
signs = np.sign([r if abs(r)>1e-9 else 0 for r in radii_orig])

analyze(radii_orig, "Step0: 原始截断值")

# ===== Step1: 全局缩放匹配EFL =====
# 对有限半径面做二分搜索找最佳缩放因子
def efl_at_scale(k):
    r2 = radii_orig.copy()
    for i in range(NS):
        if abs(radii_orig[i]) < 1e9 and abs(radii_orig[i]) > 1e-6:
            r2[i] = radii_orig[i] * k
    ym,um,_,_,_ = trace_both(r2)
    return -ym[0]/um[-1] if abs(um[-1])>1e-10 else 50

k_lo, k_hi = 0.3, 3.0
for _ in range(40):
    k_mid = (k_lo+k_hi)/2
    if efl_at_scale(k_mid) > 16.3: k_hi = k_mid
    else: k_lo = k_mid
k_best = (k_lo+k_hi)/2

radii_scaled = radii_orig.copy()
for i in range(NS):
    if abs(radii_orig[i]) < 1e9 and abs(radii_orig[i]) > 1e-6:
        radii_scaled[i] = radii_orig[i] * k_best

print(f'\n>> 全局缩放因子 k={k_best:.5f} (EFL: 19.3→16.3)')
analyze(radii_scaled, f"Step1: 全局缩放 k={k_best:.4f}")

# ===== Step2: 逐面微调使光线符合SD =====
radii = radii_scaled.copy()
for iteration in range(200):
    ym,um,yc,uc,y0 = trace_both(radii)

    for i in [1,2,3,4,6,7,8,9,10,11,12,13,14,15,16]:
        sd = data[i][4]
        if sd <= 0 or abs(radii[i]) > 1e9: continue

        combo = abs(ym[i]) + abs(yc[i])
        if combo < 1e-6: continue

        ratio = combo / sd
        sign = signs[i]

        if ratio > 1.05:
            # 光线太高 → 增大曲率(减小|R|)使光线弯更多
            factor = min(ratio, 1.5)
            radii[i] = radii[i] / factor
        elif ratio < 0.7 and iteration > 50:
            # 光线太低 → 减小曲率
            factor = max(ratio, 0.5)
            radii[i] = radii[i] / factor

        # 保持符号
        if signs[i] != 0:
            radii[i] = signs[i] * abs(radii[i])

    # 重缩放保持EFL
    ym2,um2,_,_,_ = trace_both(radii)
    efl_cur = -ym2[0]/um2[-1] if abs(um2[-1])>1e-10 else 50
    if abs(efl_cur - 16.3) > 0.3:
        efl_correction = 16.3 / efl_cur
        for j in range(NS):
            if abs(radii_orig[j]) < 1e9 and abs(radii_orig[j]) > 1e-6:
                radii[j] = radii[j] * efl_correction

analyze(radii, "Step2: SD微调后")

# ===== 输出可用于Zemax的半径 =====
print('\n===== 修正后半径 (替换到build_design2.py) =====')
print('prescription = [')
for i in range(1, NS-1):
    name, _, t, glass, sd = data[i]
    r = radii[i]
    r_s = f'{r:.4f}' if abs(r) < 1e9 else "float('inf')"
    print(f"    ('{name}', {r_s:>12s}, {t:8.4f}, '{glass}', {sd:8.4f}),")
print(']')
