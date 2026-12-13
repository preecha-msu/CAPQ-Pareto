from pathlib import Path
import subprocess

v8_root = Path(r"D:\Research\CAPQ-Pareto-V8-TDSC")
pipe_py = v8_root / "scripts" / "run_v8_complete_pipeline.py"
src = pipe_py.read_text(encoding="utf-8")

# Ensure UTF-8 decoding on pdftotext subprocess calls on Thai Windows (cp874)
src = src.replace(
    'capture_output=True, text=True, check=True).stdout',
    'capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout'
)
# Ensure dynamically calibrated slot counts in Table 10 M4 label match CSV mean_slots_M
src = src.replace(
    r"($r_{\mathrm{pad}}\!=\!8, M\!=\!1024$)",
    r"(Water-Fill, $M\!=\!{int(round(float(s_m4['mean_slots_M'])))} \le 3072$)"
)
src = src.replace(
    r"($r_{\mathrm{pad}}\!=\!6,8$)",
    r"(Water-Fill 1-CT, $\le 3072$)"
)
src = src.replace("M0: Unpad\\n(Var r=4)", "M0: Unpad\\n(Var SLA)")
src = src.replace("M3: Dummy\\n(r_pad=6)", "M3: Dummy\\n(+2 Probes)")
src = src.replace("M4: Dummy\\n(r_pad=8)", "M4: Dummy\\n(+4 Probes)")
src = src.replace("M3 Water-Filling r_pad=6 (R@10>=0.92)", "M3 Water-Filling (+2 Dummy, R@10>=0.92)")
src = src.replace("M4 Water-Filling r_pad=8 (R@10>=0.92)", "M4 Water-Filling (+4 Dummy, R@10>=0.92)")

pipe_py.write_text(src, encoding="utf-8", newline="\n")

# Step A: Execute Process 1B inside WSL2 with strict check=True
wsl_p1b = "/mnt/d/Research/CAPQ-Pareto-V8-TDSC/scripts/run_v8_p1b_sla_laa_fix.py"
subprocess.run(["wsl", "-e", "python3", "-m", "py_compile", wsl_p1b], check=True)
subprocess.run(["wsl", "-e", "python3", wsl_p1b], check=True)

# Step B: Execute Complete Windows Pipeline (Plots -> LaTeX 12p 0.00pt -> 18-Point Audit -> ReX Flat ZIP -> Zero-Touch Check)
subprocess.run(["python", "-m", "py_compile", str(pipe_py)], check=True)
subprocess.run(["python", str(pipe_py)], check=True)