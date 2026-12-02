#!/usr/bin/env python3
"""Auswertung der ersten vier Aufnahmen vom 02.12.2026 (ein Board, USB-Test-Logger).
Aufruf im Ordner analysis: python scripts/messung_20261202.py
Ergebnisse und Einordnung: docs/02_software/messung-2026-12-02.md
"""
import sys, glob, numpy as np
sys.path.insert(0, '.')
from vbt import logio, G
from vbt.rest import detect_rest
from vbt.calib import fit_accel, apply_accel
from scipy.signal import welch

files = sorted(glob.glob('data/raw/*.log'))
cal0 = None
rests_all = []
for f in files:
    log = logio.read(f); s = log.streams[0]
    if 'kal_bias_g' in log.meta:
        cal0 = {"bias_g": np.array([float(x) for x in log.meta['kal_bias_g'].split(',')]),
                "scale": np.array([float(x) for x in log.meta['kal_scale'].split(',')])}
    tm = logio.timing(s.t_us, s.odr_hz); fs = tm['fs']
    acc = s.acc_raw * s.acc_lsb; gyr = s.gyro_raw * s.gyro_lsb       # ROH, nicht interpoliert
    rests = detect_rest(acc, gyr, fs, min_dur_s=2.0)
    tc = 25 + s.temp_raw/256
    for a, b in rests:
        a2, b2 = a + int(0.3*fs), b - int(0.3*fs)
        if b2 - a2 < fs: continue
        ti = np.interp(s.t_us[(a2+b2)//2], s.temp_t_us, tc) if len(tc) else np.nan
        rests_all.append(dict(file=f[-22:-4], dur=(b2-a2)/fs, acc=acc[a2:b2].mean(0)/G, gyr=np.degrees(gyr[a2:b2].mean(0)),
                              astd=acc[a2:b2].std(0)/G*1e3, gstd=np.degrees(gyr[a2:b2].std(0)), temp=ti, seg=(a2,b2), fs=fs))
    print(f"{f[-28:]}: fs={fs:.3f} Hz, {len(rests)} Ruhephasen >= 2 s")

M = np.array([r['acc'] for r in rests_all])
print("\nRuhephasen gesamt:", len(M))
n0 = np.linalg.norm(M, axis=1); n1 = np.linalg.norm(apply_accel(M, cal0), axis=1)
print(f"|a| unkalibriert: min {n0.min():.4f} max {n0.max():.4f}  RMS-Fehler {np.sqrt(np.mean((n0-1)**2))*1e3:.1f} mg")
print(f"|a| mit Kalibrierung aus 6 Lagen: min {n1.min():.4f} max {n1.max():.4f}  RMS-Fehler {np.sqrt(np.mean((n1-1)**2))*1e3:.2f} mg, max {np.max(np.abs(n1-1))*1e3:.2f} mg")
# unabhaengige Phasen: nicht aus der gefuehrten Datei
idx = np.array(['133303' not in r['file'] for r in rests_all])
print(f"  davon unabhaengig (andere Dateien, n={idx.sum()}): vorher RMS {np.sqrt(np.mean((n0[idx]-1)**2))*1e3:.1f} mg, nachher RMS {np.sqrt(np.mean((n1[idx]-1)**2))*1e3:.2f} mg, max {np.max(np.abs(n1[idx]-1))*1e3:.2f} mg")
# deutlich verschiedene Lagen zaehlen
def distinct(M, deg=10):
    keep = []
    for m in M:
        if all(np.degrees(np.arccos(np.clip(m@k/np.linalg.norm(m)/np.linalg.norm(k), -1, 1))) > deg for k in keep): keep.append(m)
    return np.array(keep)
D = distinct(M)
print("verschiedene Lagen (>10 Grad Abstand):", len(D))
cal1 = fit_accel(M)
print("Neu-Anpassung mit allen Ruhephasen: Offset mg", np.round(cal1['bias_g']*1e3, 1), "Skala", np.round(cal1['scale'], 4), f"RMS vorher {cal1['rms_vorher_mg']:.1f} nachher {cal1['rms_nachher_mg']:.2f} mg")
print("  6-Lagen-Wert zum Vergleich: Offset mg", np.round(cal0['bias_g']*1e3, 1), "Skala", np.round(cal0['scale'], 4))
# Leave-one-file-out
for tag in sorted(set(r['file'] for r in rests_all)):
    tr = np.array([r['file'] != tag for r in rests_all])
    if tr.sum() < 6 or (~tr).sum() == 0: continue
    try:
        c = fit_accel(M[tr]); e = np.linalg.norm(apply_accel(M[~tr], c), axis=1) - 1
        print(f"  ohne {tag}: Test-RMS {np.sqrt(np.mean(e**2))*1e3:.2f} mg (n_test={(~tr).sum()})")
    except Exception as ex: print("  ", tag, ex)

print("\nKreisel-Offset je Ruhephase gegen Temperatur (dps):")
Gm = np.array([r['gyr'] for r in rests_all]); T = np.array([r['temp'] for r in rests_all])
print("  Bereich X %.3f..%.3f  Y %.3f..%.3f  Z %.3f..%.3f, Temp %.1f..%.1f" % (Gm[:,0].min(), Gm[:,0].max(), Gm[:,1].min(), Gm[:,1].max(), Gm[:,2].min(), Gm[:,2].max(), np.nanmin(T), np.nanmax(T)))
for k, ax in enumerate("XYZ"):
    p = np.polyfit(T, Gm[:,k], 1); print(f"  {ax}: Steigung {p[0]*1e3:+.1f} mdps/K, Korrelation {np.corrcoef(T, Gm[:,k])[0,1]:+.2f}")

# Rauschen roh, flache Aufnahme
log = logio.read([f for f in files if 'flach' in f][0]); s = log.streams[0]; fs = logio.timing(s.t_us, s.odr_hz)['fs']
a = s.acc_raw[int(2*fs):-int(2*fs)] * s.acc_g_per_lsb; g = s.gyro_raw[int(2*fs):-int(2*fs)] * s.gyro_dps_per_lsb
print("\nFlache Ruhe, ROH: acc std mg", np.round(a.std(0)*1e3, 2), " gyro std dps", np.round(g.std(0), 3))
for name, x, unit, sc in (("acc", a, "ug/rtHz", 1e6), ("gyro", g, "mdps/rtHz", 1e3)):
    f_, P = welch(x - x.mean(0), fs=fs, nperseg=4096, axis=0)
    band = (f_ > 20) & (f_ < 150); low = (f_ > 0.3) & (f_ < 5)
    print(f"  {name} Rauschdichte 20-150 Hz [{unit}]:", np.round(np.sqrt(P[band].mean(0))*sc, 1), " 0.3-5 Hz:", np.round(np.sqrt(P[low].mean(0))*sc, 1))
    pk = f_[1:][np.argmax(P[1:], axis=0)]; print(f"    staerkste Linie bei Hz:", np.round(pk, 1), " Verhaeltnis Spitze/Median:", np.round(P[1:].max(0)/np.median(P[1:], axis=0), 1))
# gleiche Analyse gyro X in erster Aufnahme (laengste Ruhe)
log = logio.read(files[0]); s = log.streams[0]
r0 = [r for r in rests_all if r['file'] in files[0]]; r0 = max(r0, key=lambda r: r['dur']); a2, b2 = r0['seg']
g = s.gyro_raw[a2:b2] * s.gyro_dps_per_lsb
f_, P = welch(g - g.mean(0), fs=fs, nperseg=4096, axis=0)
for lo, hi in ((0.3, 5), (5, 20), (20, 60), (60, 150), (150, 214)):
    b = (f_ >= lo) & (f_ < hi); print(f"  erste Aufnahme gyro mdps/rtHz {lo}-{hi} Hz:", np.round(np.sqrt(P[b].mean(0))*1e3, 1))

print("\nKreisel-Offset gegen Lage (g-Empfindlichkeit), Modell b = b0 + K*a + c*T:")
A = np.column_stack([np.ones(len(M)), M, T - T.mean()])
for k, ax in enumerate("XYZ"):
    p, res, *_ = np.linalg.lstsq(A, Gm[:,k], rcond=None)
    fit = A @ p; r2 = 1 - np.sum((Gm[:,k]-fit)**2)/np.sum((Gm[:,k]-Gm[:,k].mean())**2)
    print(f"  {ax}: b0 {p[0]:+.3f} dps, K [dps/g] {np.round(p[1:4], 3)}, c {p[4]*1e3:+.0f} mdps/K, R2 {r2:.2f}, Rest-RMS {np.sqrt(np.mean((Gm[:,k]-fit)**2)):.3f} dps")
A2 = np.column_stack([np.ones(len(M)), T - T.mean()])
for k, ax in enumerate("XYZ"):
    p = np.linalg.lstsq(A2, Gm[:,k], rcond=None)[0]; fit = A2 @ p
    print(f"  nur Temperatur {ax}: Rest-RMS {np.sqrt(np.mean((Gm[:,k]-fit)**2)):.3f} dps")
print("  Dauer der Ruhephasen s: min %.1f median %.1f" % (min(r['dur'] for r in rests_all), np.median([r['dur'] for r in rests_all])))
