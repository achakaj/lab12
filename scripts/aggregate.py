"""Agrege les resultats JMeter (.jtl) et docker stats du lab 12.

Usage : python scripts/aggregate.py --mode full|smoke

Entrees (results/<mode>/) :
  <fw>_<scenario>_<users>_<run>.jtl   resultats bruts JMeter (CSV)
  stats_<nom>.csv                     docker stats toutes les 2 s pendant le test
  jmcpu_<nom>.csv                     CPU du processus JMeter (charge cote injecteur)
  runs.csv, startup.csv, machine.txt  metadonnees ecrites par les scripts
Sorties :
  results/<mode>/summary_runs.csv     une ligne par execution et par type de requete
  results/<mode>/summary.csv          mediane des repetitions (framework x scenario x users x requete)
  docs/results_<mode>.md              tableaux Markdown (inclus dans le rapport)
  docs/charts/<mode>/*.png            graphiques
Les dossiers warmup/ sont ignores (echauffement ecarte).
"""

import argparse
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FW_ORDER = ["spring", "express", "laravel", "laravel_artisan"]
FW_LABEL = {
    "spring": "Spring Boot",
    "express": "Express.js",
    "laravel": "Laravel (FPM + nginx)",
    "laravel_artisan": "Laravel artisan serve (serveur de dev)",
}
# palette categorielle fixe (une couleur par framework, jamais recyclee)
FW_COLOR = {"spring": "#257de0", "express": "#f47230", "laravel": "#00b894", "laravel_artisan": "#f2a600"}
FW_STYLE = {"spring": "-", "express": "-", "laravel": "-", "laravel_artisan": "--"}
FW_MARKER = {"spring": "o", "express": "s", "laravel": "^", "laravel_artisan": "D"}
FW_SHORT = {"spring": "Spring", "express": "Express", "laravel": "Laravel", "laravel_artisan": "Artisan*"}
CONTAINER = {"spring": "spring_app", "express": "express_app", "laravel": "laravel_app", "laravel_artisan": "laravel_app"}
APP_CPU_LIMIT = 0.5
SMOKE_WARNING = "smoke, machine non dédiée, N=1, non représentatif"
UNITS = {"b": 1 / 1024 / 1024, "kib": 1 / 1024, "kb": 1 / 1000 / 1.048576, "mib": 1.0,
         "mb": 1 / 1.048576, "gib": 1024.0, "gb": 1000 / 1.048576}


def short_label(label):
    return label.split(" ")[0] if label != "ALL" else "ALL"


def parse_name(stem):
    # fw peut contenir un "_" (laravel_artisan) : on decoupe par la droite
    parts = stem.split("_")
    run, users, scenario = parts[-1], int(parts[-2]), parts[-3]
    return "_".join(parts[:-3]), scenario, users, run


def read_machine(res_dir):
    info = {}
    path = res_dir / "machine.txt"
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                info[k.strip()] = v.strip()
    return info


def mem_to_mb(text):
    m = re.match(r"\s*([0-9.]+)\s*([A-Za-z]+)", str(text))
    if not m:
        return float("nan")
    return float(m.group(1)) * UNITS.get(m.group(2).lower(), float("nan"))


def thresholds(users):
    """Seuils du sujet : (latence moyenne max en ms, erreurs max en %, libelle)."""
    if users <= 10:
        return 200, None, "moy < 200 ms, aucun 5xx"
    if users <= 50:
        return 300, 1.0, "moy < 300 ms, erreurs < 1 %"
    if users <= 100:
        return 500, 2.0, "moy < 500 ms, erreurs < 2 % (indicatif)"
    return 500, 2.0, "moy < 500 ms, erreurs < 2 %"


def verdict(row):
    max_avg, max_err, _ = thresholds(row["users"])
    ok = row["avg_ms"] < max_avg
    if max_err is None:
        ok = ok and row["http_5xx"] == 0
    else:
        ok = ok and row["error_pct"] < max_err
    return "OK" if ok else "ECHEC"


def jtl_metrics(path):
    try:
        df = pd.read_csv(path, low_memory=False)
    except pd.errors.EmptyDataError:
        print(f"fichier vide ignore : {path.name}", file=sys.stderr)
        return [], None
    if df.empty:
        return [], None
    df["end"] = df["timeStamp"] + df["elapsed"]
    t0, t1 = df["timeStamp"].min(), df["end"].max()
    duration_s = max((t1 - t0) / 1000.0, 0.001)
    code = pd.to_numeric(df["responseCode"], errors="coerce")
    df["is5xx"] = code.between(500, 599)
    df["ok"] = df["success"].astype(str).str.lower() == "true"
    rows = []
    groups = [("ALL", df)] + [(label, g) for label, g in df.groupby("label")]
    for label, g in groups:
        e = g["elapsed"]
        rows.append({
            "label": short_label(label),
            "samples": len(g),
            "avg_ms": e.mean(),
            "median_ms": e.median(),
            "p90_ms": e.quantile(0.90),
            "p95_ms": e.quantile(0.95),
            "p99_ms": e.quantile(0.99),
            "max_ms": e.max(),
            "throughput_rps": len(g) / duration_s,
            "error_pct": 100.0 * (1 - g["ok"].mean()),
            "http_5xx": int(g["is5xx"].sum()),
        })
    # lignes attendues apres le test : 3 + POST reussis - DELETE reussis
    # (le planificateur JMeter coupe des chaines POST/PUT/DELETE en cours a la fin du test)
    posts = int((df["label"].str.startswith("POST") & df["ok"]).sum())
    deletes = int((df["label"].str.startswith("DELETE") & df["ok"]).sum())
    rows[0]["expected_rows"] = 3 + posts - deletes
    return rows, (t0, t1)


def stats_metrics(path, container, window, ncpu):
    out = {}
    if not path.exists():
        return out
    st = pd.read_csv(path, sep=";")
    if st.empty:
        return out
    st["ts"] = pd.to_datetime(st["timestamp"], utc=True).astype("int64") // 10**6
    if window:
        # marge d'un intervalle d'echantillonnage autour de la fenetre JMeter
        st = st[(st["ts"] >= window[0] - 2000) & (st["ts"] <= window[1] + 2000)]
    st["cpu"] = pd.to_numeric(st["cpu%"].astype(str).str.rstrip("%"), errors="coerce")
    st["mem_mb"] = st["memusage"].astype(str).str.split("/").str[0].map(mem_to_mb)
    app = st[st["container"] == container]
    db = st[st["container"] == "mysql_lab"]
    if not app.empty:
        out.update({
            "cpu_avg_pct_limit": app["cpu"].mean() / APP_CPU_LIMIT,
            "cpu_max_pct_limit": app["cpu"].max() / APP_CPU_LIMIT,
            "cpu_avg_pct_host": app["cpu"].mean() / ncpu if ncpu else float("nan"),
            "mem_avg_mb": app["mem_mb"].mean(),
            "mem_peak_mb": app["mem_mb"].max(),
            "stats_samples": len(app),
        })
    if not db.empty:
        out["mysql_cpu_avg_pct_core"] = db["cpu"].mean()
        out["mysql_cpu_max_pct_core"] = db["cpu"].max()
    return out


def cgroup_cpu(path, window):
    """CPU moyen reel (compteur cgroup usage_usec) pendant la fenetre JMeter, en % de la limite."""
    if not path.exists():
        return {}
    df = pd.read_csv(path, sep=";").sort_values("timestamp_ms")
    if window:
        inside = df[(df["timestamp_ms"] >= window[0]) & (df["timestamp_ms"] <= window[1])]
        if len(inside) < 2:
            # test court : on prend les releves qui encadrent la fenetre (un peu de repos inclus)
            before = df[df["timestamp_ms"] <= window[0]].tail(1)
            after = df[df["timestamp_ms"] >= window[1]].head(1)
            inside = pd.concat([before, inside, after])
        df = inside
    if len(df) < 2:
        return {}
    used_s = (df["usage_usec"].iloc[-1] - df["usage_usec"].iloc[0]) / 1e6
    wall_s = (df["timestamp_ms"].iloc[-1] - df["timestamp_ms"].iloc[0]) / 1e3
    if wall_s <= 0:
        return {}
    return {"cgroup_cpu_avg_pct_limit": 100.0 * used_s / wall_s / APP_CPU_LIMIT}


def jmeter_cpu(path):
    if not path.exists():
        return {}
    df = pd.read_csv(path, sep=";")
    df = df[df["process_cpu_pct"] >= 0]
    if df.empty:
        return {}
    return {
        "jmeter_cpu_avg_pct_host": df["process_cpu_pct"].mean(),
        "jmeter_cpu_max_pct_host": df["process_cpu_pct"].max(),
        "host_cpu_avg_pct": df["system_cpu_pct"][df["system_cpu_pct"] >= 0].mean(),
    }


def collect(res_dir, ncpu):
    runs_meta = {}
    if (res_dir / "runs.csv").exists():
        meta = pd.read_csv(res_dir / "runs.csv", sep=";")
        runs_meta = {r["name"]: r for _, r in meta.iterrows()}
    records = []
    for jtl in sorted(res_dir.glob("*.jtl")):
        fw, scenario, users, run = parse_name(jtl.stem)
        rows, window = jtl_metrics(jtl)
        res = stats_metrics(res_dir / f"stats_{jtl.stem}.csv", CONTAINER.get(fw, ""), window, ncpu)
        jm = jmeter_cpu(res_dir / f"jmcpu_{jtl.stem}.csv")
        jm.update(cgroup_cpu(res_dir / f"stats_{jtl.stem}.cgroup.csv", window))
        meta = runs_meta.get(jtl.stem)
        for r in rows:
            rec = {"name": jtl.stem, "framework": fw, "scenario": scenario, "users": users, "run": run}
            rec.update(r)
            rec.update(res)
            rec.update(jm)
            if meta is not None:
                rec["rows_after"] = meta["rows_after"]
                rec["log_errors"] = meta["log_errors"]
                rec["oom_killed"] = meta["oom_killed"]
            records.append(rec)
    return pd.DataFrame(records)


def median_over_runs(per_run):
    keys = ["framework", "scenario", "users", "label"]
    num_cols = [c for c in per_run.columns if c not in keys + ["name", "run", "oom_killed"]
                and pd.api.types.is_numeric_dtype(per_run[c])]
    med = per_run.groupby(keys)[num_cols].median().reset_index()
    med["runs"] = per_run.groupby(keys)["run"].nunique().values
    med["verdict"] = med.apply(verdict, axis=1)
    med["fw_rank"] = med["framework"].map({f: i for i, f in enumerate(FW_ORDER)})
    return med.sort_values(["scenario", "label", "fw_rank", "users"]).drop(columns="fw_rank")


def fmt(v, digits=1):
    if pd.isna(v):
        return "n/d"
    return f"{v:.{digits}f}"


def markdown(med, per_run, res_dir, mode, info):
    lines = []
    title_note = f" ({SMOKE_WARNING})" if mode == "smoke" else ""
    lines.append(f"<!-- fichier produit par scripts/aggregate.py --mode {mode}, ne pas modifier a la main -->")
    lines.append(f"### Resultats mode `{mode}`{title_note}\n")
    if mode == "smoke":
        lines.append(f"> **Attention : {SMOKE_WARNING}.** Durees de 10 s, une seule repetition, "
                     "machine partagee avec d'autres builds pendant les mesures. Ces chiffres valident "
                     "seulement la chaine de mesure ; ils ne permettent aucune conclusion sur les frameworks.\n")
    lines.append(f"Machine : {info.get('cpu_model', 'n/d')}, {info.get('nproc', '?')} threads logiques, "
                 f"{info.get('ram_mb', '?')} Mo de RAM, {info.get('os', '')}. Docker {info.get('docker_version', '?')} "
                 f"({info.get('docker_ncpu', '?')} CPU et {info.get('docker_mem_mb', '?')} Mo visibles par la VM Docker).\n")
    lines.append("Colonnes : latences en ms ; debit en requetes/s ; CPU en % de la limite de 0,5 CPU "
                 "(100 % = limite atteinte) ; memoire en Mo ; valeurs = mediane des repetitions (N indique).\n")

    for scenario, title in [("read", "Scenario lecture (GET /api/products)"),
                            ("crud", "Scenario ecriture (POST puis PUT puis DELETE)")]:
        sub = med[(med["scenario"] == scenario) & (med["label"] == "ALL")]
        if sub.empty:
            continue
        lines.append(f"#### {title}{title_note}\n")
        lines.append("| API | Users | N | Moy | Med | P90 | P95 | P99 | Debit | Err % | CPU moy | CPU max | Mem moy | Mem pic | Verdict |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
        for _, r in sub.iterrows():
            lines.append(
                f"| {FW_SHORT.get(r['framework'], r['framework'])} | {r['users']} | {r['runs']} | {fmt(r['avg_ms'])} | "
                f"{fmt(r['median_ms'])} | {fmt(r['p90_ms'])} | {fmt(r['p95_ms'])} | {fmt(r['p99_ms'])} | "
                f"{fmt(r['throughput_rps'])} | {fmt(r['error_pct'], 2)} | {fmt(r.get('cpu_avg_pct_limit'))} | "
                f"{fmt(r.get('cpu_max_pct_limit'))} | {fmt(r.get('mem_avg_mb'))} | {fmt(r.get('mem_peak_mb'))} | "
                f"{r['verdict']} |")
        lines.append("\nSeuils du verdict : " + " ; ".join(
            f"{u} utilisateurs, {thresholds(u)[2]}" for u in sorted(sub["users"].unique()))
            + ". CPU moy et max : docker stats. *Artisan = Laravel sur php artisan serve (serveur de dev).\n")
        if scenario == "crud":
            det = med[(med["scenario"] == "crud") & (med["label"] != "ALL")]
            if not det.empty:
                lines.append(f"#### Detail par type de requete (scenario ecriture){title_note}\n")
                lines.append("| API | Users | Requete | Echantillons | Moy | P95 | P99 | Debit | Erreurs % | Verdict |")
                lines.append("|---|---:|---|---:|---:|---:|---:|---:|---:|---|")
                for _, r in det.sort_values(["framework", "users", "label"],
                                            key=lambda s: s.map({f: i for i, f in enumerate(FW_ORDER)})
                                            if s.name == "framework" else s).iterrows():
                    lines.append(
                        f"| {FW_SHORT.get(r['framework'], r['framework'])} | {r['users']} | {r['label']} | "
                        f"{int(r['samples'])} | {fmt(r['avg_ms'])} | {fmt(r['p95_ms'])} | {fmt(r['p99_ms'])} | "
                        f"{fmt(r['throughput_rps'])} | {fmt(r['error_pct'], 2)} | {r['verdict']} |")
                lines.append("")

    allrows = med[med["label"] == "ALL"]
    lines.append(f"#### Controles : injecteur JMeter, MySQL, etat de la base, logs{title_note}\n")
    lines.append("| API | Scen. | Users | JMeter moy (% hote) | JMeter max | Hote moy (%) | API cgroup (% limite) | MySQL (% coeur) | Lignes apres | Lignes attendues | ERROR | OOM |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    oom = per_run[per_run["label"] == "ALL"].groupby(["framework", "scenario", "users"])["oom_killed"].apply(
        lambda s: "oui" if s.astype(str).str.lower().eq("true").any() else "non") if "oom_killed" in per_run else None
    for _, r in allrows.iterrows():
        o = oom.get((r["framework"], r["scenario"], r["users"]), "n/d") if oom is not None else "n/d"
        lines.append(
            f"| {FW_SHORT.get(r['framework'], r['framework'])} | {r['scenario']} | {r['users']} | {fmt(r.get('jmeter_cpu_avg_pct_host'))} | "
            f"{fmt(r.get('jmeter_cpu_max_pct_host'))} | {fmt(r.get('host_cpu_avg_pct'))} | "
            f"{fmt(r.get('cgroup_cpu_avg_pct_limit'))} | "
            f"{fmt(r.get('mysql_cpu_avg_pct_core'))} | {fmt(r.get('rows_after'), 0)} | "
            f"{fmt(r.get('expected_rows'), 0)} | {fmt(r.get('log_errors'), 0)} | {o} |")
    lines.append("\nLignes attendues = 3 + POST reussis - DELETE reussis : en fin de test le planificateur JMeter "
                 "interrompt des chaines POST, PUT, DELETE en cours, il reste donc des lignes. Si les deux colonnes "
                 "sont egales, aucune ligne n'a ete perdue ni dupliquee. La base est remise a 3 lignes apres chaque test. "
                 "CPU API cgroup = compteur usage_usec du conteneur sur la fenetre du test (valeur exacte, "
                 "contrairement a docker stats qui peut depasser 100 % de la limite) ; n/d si non releve.\n")

    startup = res_dir / "startup.csv"
    if startup.exists():
        st = pd.read_csv(startup, sep=";")
        if not st.empty:
            lines.append(f"#### Temps jusqu'a l'etat healthy apres demarrage du conteneur{title_note}\n")
            lines.append("| Framework | Mesures | Mediane (s) | Min (s) | Max (s) |")
            lines.append("|---|---:|---:|---:|---:|")
            for fw, g in st.groupby("framework"):
                s = g["seconds_to_healthy"]
                lines.append(f"| {fw} | {len(s)} | {s.median():.0f} | {s.min():.0f} | {s.max():.0f} |")
            lines.append("\nResolution : 1 s (sondage de docker inspect), intervalle du healthcheck : 5 s, "
                         "donc la valeur surestime le demarrage reel de 0 a 5 s.\n")
    return "\n".join(lines) + "\n"


def charts(med, out_dir, mode):
    out_dir.mkdir(parents=True, exist_ok=True)
    note = f"\n({SMOKE_WARNING})" if mode == "smoke" else ""
    made = []
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                         "grid.color": "#e6e6e6", "grid.linewidth": 0.8, "font.size": 9})

    def series(sub, col):
        for fw in FW_ORDER:
            g = sub[sub["framework"] == fw].sort_values("users")
            if not g.empty and col in g:
                yield fw, g["users"], g[col]

    def line_chart(sub, col, ylabel, title, fname, ax=None):
        own = ax is None
        if own:
            fig, ax = plt.subplots(figsize=(7, 4.2))
        for fw, x, y in series(sub, col):
            ax.plot(x, y, FW_STYLE[fw], color=FW_COLOR[fw], marker=FW_MARKER[fw], linewidth=2,
                    markersize=6, label=FW_LABEL[fw])
        ax.set_xlabel("utilisateurs virtuels")
        ax.set_ylabel(ylabel)
        ax.set_title(title, fontsize=10)
        ax.set_xticks(sorted(sub["users"].unique()))
        if own:
            ax.set_ylim(bottom=0)
            ax.legend(frameon=False, fontsize=8)
            fig.tight_layout()
            fig.savefig(out_dir / fname, dpi=120)
            plt.close(fig)
            made.append(fname)

    for scenario, sname in [("read", "lecture"), ("crud", "ecriture")]:
        sub = med[(med["scenario"] == scenario) & (med["label"] == "ALL")]
        if sub.empty:
            continue
        # latence : moyenne et P95 en petits multiples (meme unite, deux panneaux)
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
        line_chart(sub, "avg_ms", "latence (ms)", "Moyenne", None, ax=axes[0])
        line_chart(sub, "p95_ms", "latence (ms)", "P95", None, ax=axes[1])
        axes[0].relim()
        axes[0].autoscale_view()
        axes[0].set_ylim(bottom=0)
        axes[0].legend(frameon=False, fontsize=8)
        fig.suptitle(f"Latence vs utilisateurs, scenario {sname}{note}", fontsize=11)
        fig.tight_layout()
        fname = f"{scenario}_latence.png"
        fig.savefig(out_dir / fname, dpi=120)
        plt.close(fig)
        made.append(fname)
        line_chart(sub, "throughput_rps", "requetes / s", f"Debit vs utilisateurs, scenario {sname}{note}",
                   f"{scenario}_debit.png")
        # compteur cgroup si disponible (docker stats renvoie parfois 0 % ou plus de 100 % de la limite)
        cpu_col = "cgroup_cpu_avg_pct_limit" if sub.get("cgroup_cpu_avg_pct_limit") is not None \
            and sub["cgroup_cpu_avg_pct_limit"].notna().any() else "cpu_avg_pct_limit"
        cpu_src = "compteur cgroup" if cpu_col.startswith("cgroup") else "docker stats"
        line_chart(sub, cpu_col, f"CPU moyen (% de la limite 0,5 CPU, {cpu_src})",
                   f"CPU moyen de l'API vs utilisateurs, scenario {sname}{note}", f"{scenario}_cpu.png")
        line_chart(sub, "mem_peak_mb", "memoire pic (Mo, limite 512)",
                   f"Memoire pic de l'API vs utilisateurs, scenario {sname}{note}", f"{scenario}_memoire.png")
        line_chart(sub, "error_pct", "erreurs (%)", f"Taux d'erreur vs utilisateurs, scenario {sname}{note}",
                   f"{scenario}_erreurs.png")
    return made


def update_report(md_text, mode):
    """Remplace dans docs/RAPPORT.md la section entre les marqueurs du mode donne."""
    report = ROOT / "docs" / "RAPPORT.md"
    begin, end = f"<!-- RESULTATS_{mode.upper()}:DEBUT -->", f"<!-- RESULTATS_{mode.upper()}:FIN -->"
    if not report.exists():
        return False
    text = report.read_text(encoding="utf-8")
    if begin not in text or end not in text:
        return False
    head, rest = text.split(begin, 1)
    _, tail = rest.split(end, 1)
    # chemins des graphiques relatifs a docs/
    imgs = "\n".join(
        f"![{p.stem}](charts/{mode}/{p.name})" for p in sorted((ROOT / "docs" / "charts" / mode).glob("*.png")))
    report.write_text(f"{head}{begin}\n{md_text}\n{imgs}\n{end}{tail}", encoding="utf-8")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", default="full", choices=["full", "smoke"])
    args = parser.parse_args()

    res_dir = ROOT / "results" / args.mode
    if not res_dir.exists() or not list(res_dir.glob("*.jtl")):
        print(f"aucun .jtl dans {res_dir}", file=sys.stderr)
        return 1
    info = read_machine(res_dir)
    try:
        ncpu = int(info.get("docker_ncpu") or info.get("nproc") or 0)
    except ValueError:
        ncpu = 0

    per_run = collect(res_dir, ncpu)
    per_run.to_csv(res_dir / "summary_runs.csv", index=False, float_format="%.3f")
    med = median_over_runs(per_run)
    med.to_csv(res_dir / "summary.csv", index=False, float_format="%.3f")

    docs = ROOT / "docs"
    md_text = markdown(med, per_run, res_dir, args.mode, info)
    (docs / f"results_{args.mode}.md").write_text(md_text, encoding="utf-8")
    try:
        made = charts(med, docs / "charts" / args.mode, args.mode)
    except (ValueError, OverflowError) as err:
        # un graphique rate ne doit pas empecher l'ecriture des tableaux
        print(f"graphiques incomplets : {err}", file=sys.stderr)
        made = sorted(p.name for p in (docs / "charts" / args.mode).glob("*.png"))
    if update_report(md_text, args.mode):
        print(f"docs/RAPPORT.md mis a jour (section RESULTATS_{args.mode.upper()})")
    print(f"{len(per_run)} lignes par execution, {len(med)} lignes agregees, {len(made)} graphiques")
    print(f"-> {res_dir / 'summary.csv'}, docs/results_{args.mode}.md, docs/charts/{args.mode}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
