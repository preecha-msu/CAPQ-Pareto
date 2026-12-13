from pathlib import Path
import re

roots = {
    "V6_TCC": Path(r"D:\Research\CAPQ-Pareto-V6\08_manuscript_ieee_tcc_v6"),
    "V7_TNSM": Path(r"D:\Research\CAPQ-Pareto-V7-TNSM\08_manuscript_ieee_tnsm_v7"),
    "V8_TDSC_CUR": Path(r"D:\Research\CAPQ-Pareto-V8-TDSC\08_manuscript_ieee_tdsc_v8"),
}

for tag, ms_dir in roots.items():
    print("=" * 86)
    print(f"=== [{tag}] PATH: {ms_dir} (Exists={ms_dir.exists()}) ===")
    if not ms_dir.exists():
        continue
    main_p = ms_dir / "main.tex"
    supp_p = ms_dir / "supplement.tex"
    bib_p = ms_dir / "references.bib"

    if main_p.is_file():
        m_txt = main_p.read_text(encoding="utf-8", errors="replace")
        secs = re.findall(r"\\section\{([^}]+)\}", m_txt)
        subsecs = re.findall(r"\\subsection\{([^}]+)\}", m_txt)
        figs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", m_txt)
        inputs = re.findall(r"\\input\{([^}]+)\}", m_txt)
        caps = re.findall(r"\\caption\{([^}]+)\}", m_txt)
        cites = set()
        for c in re.findall(r"\\cite\{([^}]+)\}", m_txt):
            for k in c.split(","):
                cites.add(k.strip())
        print(f"  main.tex       : {main_p.stat().st_size:,} B | Sections={len(secs)} | Subsections={len(subsecs)} | "
              f"Figures={len(figs)} | Inputs={len(inputs)} | InlineCaptions={len(caps)} | UniqueCites={len(cites)}")
        print(f"  Sections       : {secs}")
        print(f"  Main Figures   : {figs}")
        print(f"  Table Inputs   : {inputs}")

        # Print exact author, thanks, AI disclosure, and biography lines from V6/V7
        if tag in ("V6_TCC", "V7_TNSM"):
            m_auth = re.search(r"\\author\{[\s\S]*?(?=\\markboth|\\IEEEtitleabstractindextext|\\maketitle)", m_txt)
            if m_auth:
                print("  --- Exact Author/DOI Block ---")
                print("  " + "\n  ".join(m_auth.group(0).splitlines()[:12]))
            m_tail = m_txt[-1800:]
            print("  --- Exact Tail (Ack / AI Disclosure / Biography) ---")
            print("  " + "\n  ".join(m_tail.splitlines()[-22:]))

    if supp_p.is_file():
        s_txt = supp_p.read_text(encoding="utf-8", errors="replace")
        s_secs = re.findall(r"\\section\{([^}]+)\}", s_txt)
        s_figs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", s_txt)
        s_inputs = re.findall(r"\\input\{([^}]+)\}", s_txt)
        print(f"  supplement.tex : {supp_p.stat().st_size:,} B | Sections={len(s_secs)} | SuppFigures={len(s_figs)} | Inputs={len(s_inputs)}")
        print(f"  Supp Sections  : {s_secs}")
        print(f"  Supp Figures   : {s_figs}")

    if bib_p.is_file():
        b_txt = bib_p.read_text(encoding="utf-8", errors="replace")
        b_keys = re.findall(r"@\w+\{([^,\s]+),", b_txt)
        print(f"  references.bib : {bib_p.stat().st_size:,} B | TotalBibEntries={len(b_keys)}")

    tab_dir = ms_dir / "tables"
    if tab_dir.is_dir():
        t_files = sorted([f.name for f in tab_dir.glob("*.tex")])
        print(f"  tables/*.tex   : ({len(t_files)}) {t_files}")

# Check exact Fig 1 generator scripts available in V6 / V7 workspaces
for ws in [
    Path(r"D:\Research\CAPQ-Pareto-V6\11_v6_workspace"),
    Path(r"D:\Research\CAPQ-Pareto-V7-TNSM\12_v7_tnsm_workspace"),
]:
    if ws.is_dir():
        f1_scripts = sorted([p.name for p in ws.glob("*fig1*.py")] + [p.name for p in ws.glob("*build*.py")])
        print(f"[WORKSPACE {ws.name}] Scripts: {f1_scripts}")