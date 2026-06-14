"""
Interface graphique GMPD — conforme aux maquettes :
  - Paramètres (scénario)
  - Topologie du Réseau (carte 2D + statistiques en temps réel à droite)
  - Métriques de Performance (8 graphiques : 6 courbes + 2 barres)
"""

import sys
import os

# Répertoire du script pour que les imports (gmpd_network, gmpd_embedded_viz) fonctionnent
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import queue
import subprocess

try:
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

try:
    from gmpd_embedded_viz import (
        create_figure_topology,
        create_figure_metrics,
        draw_topology_static,
        draw_topology_nodes,
        draw_stats_panel,
        draw_metrics_panel,
    )
    HAS_EMBEDDED_VIZ = True
except ImportError:
    HAS_EMBEDDED_VIZ = False

VALEURS_NOEUDS = [10, 20, 40, 80, 100]
DUREES = [60, 180, 300, 600]
RUNS = [1, 2, 3, 5, 10]
# Paramètres d'architecture (par zone) figés à la topologie par défaut:
# Zone 1 : 2 GW, 2 NS, 1 DS
# Zone 2 : 1 GW, 1 NS, 1 DS
NB_GW_PAR_ZONE = ["2"]  # utilisé pour Zone 1
NB_NS_PAR_ZONE = ["2"]  # utilisé pour Zone 1
NB_DS_PAR_ZONE = ["1"]  # utilisé pour chaque zone


class InterfaceSimulation(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GMPD Simulation - Network Topology & Metrics")
        self.geometry("1000x640")
        self.resizable(True, True)
        self.configure(bg="#f5f5f5")

        # Barre de menus (Résultats) – police agrandie et en gras
        menubar = tk.Menu(self, font=("Segoe UI", 10, "bold"))
        self.config(menu=menubar)
        menu_resultats = tk.Menu(menubar, tearoff=0, font=("Segoe UI", 10, "bold"))
        menubar.add_cascade(label="Results", menu=menu_resultats)
        # Run full comparison directly
        menu_resultats.add_command(
            label="Run comparison (GMPD vs LoRaWAN+DS-C)",
            command=lambda: self.lancer_simulation(force_compare=True),
        )
        menu_resultats.add_separator()
        menu_resultats.add_command(
            label="Show results (GMPD vs LoRaWAN+DS-C)",
            command=self._ouvrir_resultats_comparaison,
        )
        menu_resultats.add_separator()
        menu_resultats.add_command(
            label="Generate comparison 10–100 nodes (T_sim, T_total HO & PDR)",
            command=self._generer_comparaison_multi_noeuds,
        )
        
        self.metrics_queue = queue.Queue()
        self.sim_running = False
        self.sim_thread = None
        self.evolution = []  # list of dicts (metrics over time)
        self.current_metrics = None
        self.current_topo = None
        self.current_metrics_lorawan = None  # pour comparaison GMPD vs LoRaWAN+DS-C
        
        style = ttk.Style()
        style.theme_use("clam")
        # Onglets plus visibles : police plus grande et en gras
        style.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"))
        
        self.notebook = ttk.Notebook(self, padding=6)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        
        self.onglet_parametres = ttk.Frame(self.notebook, padding=16)
        self.onglet_topo = ttk.Frame(self.notebook, padding=8)
        self.onglet_metriques = ttk.Frame(self.notebook, padding=8)
        self.onglet_compare = ttk.Frame(self.notebook, padding=16)
        
        self.notebook.add(self.onglet_parametres, text="  Parameters  ")
        self.notebook.add(self.onglet_topo, text="  Network Topology  ")
        self.notebook.add(self.onglet_metriques, text="  Performance Metrics  ")
        self.notebook.add(self.onglet_compare, text="  Results (GMPD vs LoRaWAN+DS-C)  ")
        
        self.creer_onglet_parametres()
        self.creer_onglet_topologie()
        self.creer_onglet_metriques_graphs()
        self.creer_onglet_comparaison()
        
        self.status_var = tk.StringVar(value="Ready. Select parameters and run the simulation.")
        ttk.Label(self, textvariable=self.status_var, font=("Segoe UI", 9), foreground="gray", padding=(8, 4)).pack(side=tk.BOTTOM, fill=tk.X)
    
    def _get_arch_params(self):
        """Récupère la configuration GW/NS/DS par zone depuis l'interface."""
        try:
            gw_z1 = int(self.combo_gw_z1.get())
            gw_z2 = int(self.combo_gw_z2.get())
            ns_z1 = int(self.combo_ns_z1.get())
            ns_z2 = int(self.combo_ns_z2.get())
            ds_z1 = int(self.combo_ds_z1.get())
            ds_z2 = int(self.combo_ds_z2.get())
        except Exception:
            # Valeurs par défaut (topologie de base)
            gw_z1, gw_z2 = 2, 1
            ns_z1, ns_z2 = 2, 1
            ds_z1, ds_z2 = 1, 1
        return {
            "gw_z1": gw_z1, "gw_z2": gw_z2,
            "ns_z1": ns_z1, "ns_z2": ns_z2,
            "ds_z1": ds_z1, "ds_z2": ds_z2,
        }

    def _ouvrir_resultats_comparaison(self):
        """Ouvre l'onglet de résultats GMPD vs LoRaWAN+DS-C à partir du menu."""
        # Si aucune comparaison n'a encore été calculée, guider l'utilisateur.
        if not self.current_metrics or not self.current_metrics_lorawan:
            messagebox.showinfo(
                "Results",
                "No comparison results found.\n\n"
                "In the « Parameters » tab, choose "
                "« Compare (GMPD vs LoRaWAN+DS-C) » then run a simulation."
            )
            self.notebook.select(self.onglet_parametres)
            return
        # Met à jour le tableau si besoin et affiche l'onglet de comparaison.
        self._afficher_comparaison(self.current_metrics, self.current_metrics_lorawan)
        self.notebook.select(self.onglet_compare)

    def _generer_comparaison_multi_noeuds(self):
        """Génère une comparaison GMPD vs LoRaWAN+DS-C pour plusieurs nombres de nœuds (10 à 100)."""
        if self.sim_running:
            messagebox.showinfo(
                "Simulation in progress",
                "Please wait for the current simulation to finish before starting the multi-node study."
            )
            return

        self.sim_running = True
        self.btn_lancer.config(state=tk.DISABLED)
        self.status_var.set("Generating comparison results (10–100 nodes)...")

        def worker():
            try:
                import simpy
                from gmpd_network import GMPDNetwork
                from analyze_results import analyze_results, plot_results

                results = {}
                try:
                    duree = float(self.combo_duree.get())
                except Exception:
                    duree = 180.0
                try:
                    nb_runs = int(self.combo_runs.get())
                except Exception:
                    nb_runs = 5
                nb_runs = max(1, min(nb_runs, 20))  # entre 1 et 20

                arch_cfg = self._get_arch_params()
                ns_per_zone = [arch_cfg["ns_z1"], arch_cfg["ns_z2"]]

                def mean(lst):
                    return sum(lst) / len(lst) if lst else 0.0

                for noeuds in VALEURS_NOEUDS:
                    # GMPD : nb_runs simulations puis moyenne
                    list_g = []
                    for _ in range(nb_runs):
                        env = simpy.Environment()
                        net_g = GMPDNetwork(env, num_nodes=noeuds, baseline_centralized=False, ns_per_zone=ns_per_zone)
                        for ed in net_g.end_devices:
                            env.process(ed.move())
                            env.process(ed.transmit(net_g))
                        env.run(until=duree)
                        list_g.append(self._export_metrics_for_analysis(net_g.get_metrics()))
                    avg_g = {
                        "avg_handover_latency_ms": mean([x["avg_handover_latency_ms"] for x in list_g]),
                        "avg_handover_latency_total_ms": mean([x["avg_handover_latency_total_ms"] for x in list_g]),
                        "avg_pdr_percent": mean([x["avg_pdr_percent"] for x in list_g]),
                        "avg_energy_per_node_mj": mean([x["avg_energy_per_node_mj"] for x in list_g]),
                        "throughput_bytes_per_sec": mean([x["throughput_bytes_per_sec"] for x in list_g]),
                        "handover_success_rate_percent": mean([x["handover_success_rate_percent"] for x in list_g]),
                        "jitter_ms": mean([x["jitter_ms"] for x in list_g]),
                    }
                    results[f"GMPD_{noeuds}nodes"] = avg_g

                    # LoRaWAN+DS-C : nb_runs simulations puis moyenne
                    list_l = []
                    for _ in range(nb_runs):
                        env = simpy.Environment()
                        net_l = GMPDNetwork(env, num_nodes=noeuds, baseline_centralized=True, ns_per_zone=ns_per_zone)
                        for ed in net_l.end_devices:
                            env.process(ed.move())
                            env.process(ed.transmit(net_l))
                        env.run(until=duree)
                        list_l.append(self._export_metrics_for_analysis(net_l.get_metrics()))
                    avg_l = {
                        "avg_handover_latency_ms": mean([x["avg_handover_latency_ms"] for x in list_l]),
                        "avg_handover_latency_total_ms": mean([x["avg_handover_latency_total_ms"] for x in list_l]),
                        "avg_pdr_percent": mean([x["avg_pdr_percent"] for x in list_l]),
                        "avg_energy_per_node_mj": mean([x["avg_energy_per_node_mj"] for x in list_l]),
                        "throughput_bytes_per_sec": mean([x["throughput_bytes_per_sec"] for x in list_l]),
                        "handover_success_rate_percent": mean([x["handover_success_rate_percent"] for x in list_l]),
                        "jitter_ms": mean([x["jitter_ms"] for x in list_l]),
                    }
                    results[f"LoRaWAN_DS_{noeuds}nodes"] = avg_l

                try:
                    analysis = analyze_results(results)
                    # Affichage direct dans l'onglet Résultats (tableau Latence & PDR)
                    self.after(0, lambda a=analysis: self._afficher_comparaison_multi_noeuds(a))
                    self.after(0, lambda: self.notebook.select(self.onglet_compare))
                    # Génération des fichiers PNG dans results/ (comme lancer.bat)
                    plot_results(analysis, output_dir="results")
                    msg = (
                        f"Multi-node study completed (average over {nb_runs} runs per configuration).\n"
                        "The T_sim HO, T_total HO & PDR table has been updated in the Results tab,\n"
                        "and detailed plots were saved in the results/ folder."
                    )
                    self.after(0, lambda: messagebox.showinfo("Results", msg))
                except Exception as e:
                    self.after(0, lambda: messagebox.showerror(
                        "Results error",
                        f"Unable to process comparison results: {e}"
                    ))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror(
                    "Simulation error",
                    f"Error during multi-node study: {e}"
                ))
            finally:
                def _done():
                    self.sim_running = False
                    self.btn_lancer.config(state=tk.NORMAL)
                    self.status_var.set(
                        "Multi-node study completed. Plots available in the results/ folder."
                    )
                self.after(0, _done)

        threading.Thread(target=worker, daemon=True).start()

    def creer_onglet_parametres(self):
        f = self.onglet_parametres
        ttk.Label(f, text="Simulation scenario", font=("Segoe UI", 12, "bold")).pack(anchor=tk.W, pady=(0, 12))
        row1 = ttk.Frame(f)
        row1.pack(fill=tk.X, pady=6)
        ttk.Label(row1, text="Number of nodes:", width=18, anchor=tk.W).pack(side=tk.LEFT)
        self.combo_noeuds = ttk.Combobox(row1, values=[str(n) for n in VALEURS_NOEUDS], state="readonly", width=10)
        self.combo_noeuds.pack(side=tk.LEFT, padx=(8, 0))
        self.combo_noeuds.set("10")
        row2 = ttk.Frame(f)
        row2.pack(fill=tk.X, pady=6)
        ttk.Label(row2, text="Duration (s):", width=18, anchor=tk.W).pack(side=tk.LEFT)
        self.combo_duree = ttk.Combobox(row2, values=[str(d) for d in DUREES], state="readonly", width=10)
        self.combo_duree.pack(side=tk.LEFT, padx=(8, 0))
        self.combo_duree.set("180")
        row3 = ttk.Frame(f)
        row3.pack(fill=tk.X, pady=6)
        ttk.Label(row3, text="Number of runs:", width=18, anchor=tk.W).pack(side=tk.LEFT)
        self.combo_runs = ttk.Combobox(row3, values=[str(r) for r in RUNS], state="readonly", width=10)
        self.combo_runs.pack(side=tk.LEFT, padx=(8, 0))
        self.combo_runs.set("5")
        # Paramètres d'architecture par zone (GW / NS / DS)
        ttk.Label(f, text="Architecture per zone", font=("Segoe UI", 11, "bold")).pack(anchor=tk.W, pady=(16, 4))
        grid_arch = ttk.Frame(f)
        grid_arch.pack(fill=tk.X, pady=4)
        # En-têtes
        ttk.Label(grid_arch, text="", width=18).grid(row=0, column=0)
        ttk.Label(grid_arch, text="Zone 1", width=10, anchor=tk.CENTER).grid(row=0, column=1, padx=4)
        ttk.Label(grid_arch, text="Zone 2", width=10, anchor=tk.CENTER).grid(row=0, column=2, padx=4)
        # GW par zone
        ttk.Label(grid_arch, text="GW per zone:", width=18, anchor=tk.W).grid(row=1, column=0, sticky="w")
        # Zone 1 : 2 GW (valeur figée)
        self.combo_gw_z1 = ttk.Combobox(grid_arch, values=NB_GW_PAR_ZONE, state="readonly", width=8)
        self.combo_gw_z1.grid(row=1, column=1, padx=4)
        self.combo_gw_z1.set("2")
        # Zone 2 : 1 GW (valeur figée)
        self.combo_gw_z2 = ttk.Combobox(grid_arch, values=["1"], state="readonly", width=8)
        self.combo_gw_z2.grid(row=1, column=2, padx=4)
        self.combo_gw_z2.set("1")
        # NS par zone
        ttk.Label(grid_arch, text="NS per zone:", width=18, anchor=tk.W).grid(row=2, column=0, sticky="w", pady=2)
        # Zone 1 : 2 NS (valeur figée)
        self.combo_ns_z1 = ttk.Combobox(grid_arch, values=NB_NS_PAR_ZONE, state="readonly", width=8)
        self.combo_ns_z1.grid(row=2, column=1, padx=4)
        self.combo_ns_z1.set("2")
        # Zone 2 : 1 NS (valeur figée)
        self.combo_ns_z2 = ttk.Combobox(grid_arch, values=["1"], state="readonly", width=8)
        self.combo_ns_z2.grid(row=2, column=2, padx=4)
        self.combo_ns_z2.set("1")
        # DS par zone
        ttk.Label(grid_arch, text="DS per zone:", width=18, anchor=tk.W).grid(row=3, column=0, sticky="w", pady=2)
        # Zone 1 : 1 DS (valeur figée)
        self.combo_ds_z1 = ttk.Combobox(grid_arch, values=NB_DS_PAR_ZONE, state="readonly", width=8)
        self.combo_ds_z1.grid(row=3, column=1, padx=4)
        self.combo_ds_z1.set("1")
        # Zone 2 : 1 DS (valeur figée)
        self.combo_ds_z2 = ttk.Combobox(grid_arch, values=NB_DS_PAR_ZONE, state="readonly", width=8)
        self.combo_ds_z2.grid(row=3, column=2, padx=4)
        self.combo_ds_z2.set("1")
        # Menu GMPD vs LoRaWAN+DS-C
        row_arch = ttk.Frame(f)
        row_arch.pack(fill=tk.X, pady=10)
        ttk.Label(row_arch, text="Architecture :", width=18, anchor=tk.W).pack(side=tk.LEFT)
        # Deux architectures possibles uniquement : GMPD ou LoRaWAN+DS-C
        self.combo_architecture = ttk.Combobox(
            row_arch,
            values=["GMPD", "LoRaWAN+DS-C"],
            state="readonly",
            width=20
        )
        self.combo_architecture.pack(side=tk.LEFT, padx=(8, 0))
        self.combo_architecture.set("GMPD")
        ttk.Separator(f, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=16)
        self.btn_lancer = ttk.Button(f, text="Run simulation", command=self.lancer_simulation, padding=(24, 10))
        self.btn_lancer.pack(pady=12)
    
    def creer_onglet_topologie(self):
        f = self.onglet_topo
        ttk.Label(f, text="GMPD Simulation - Network Topology (embedded matplotlib)", font=("Segoe UI", 12, "bold")).pack(anchor=tk.W, pady=(0, 8))
        if not (HAS_MATPLOTLIB and HAS_EMBEDDED_VIZ):
            ttk.Label(f, text="Install matplotlib and run from the GMPD folder to display embedded topology.", font=("Segoe UI", 10), foreground="gray").pack(pady=20)
            self.fig_topo = self.ax_topo = self.ax_stats = self.canvas_topo = None
            return
        # Figure agrandie pour la topologie et les statistiques
        self.fig_topo, self.ax_topo, self.ax_stats = create_figure_topology(figsize=(16, 8.5))
        self.canvas_topo = FigureCanvasTkAgg(self.fig_topo, master=f)
        self.canvas_topo.get_tk_widget().pack(fill=tk.BOTH, expand=True, pady=4)
        # Dessiner la topologie avec la configuration actuelle par zone
        arch = self._get_arch_params()
        draw_topology_static(self.ax_topo, arch)
        draw_stats_panel(self.ax_stats, None)
        self.canvas_topo.draw_idle()
    
    def _update_embedded_viz(self, m, topo):
        """Met à jour les figures matplotlib intégrées (topologie + métriques)."""
        if HAS_EMBEDDED_VIZ and self.canvas_topo and self.ax_topo is not None:
            arch = self._get_arch_params()
            draw_topology_static(self.ax_topo, arch)
            draw_topology_nodes(self.ax_topo, topo)
            draw_stats_panel(self.ax_stats, m)
            self.canvas_topo.draw_idle()
        if HAS_EMBEDDED_VIZ and self.canvas_metrics and self.axes_metrics is not None:
            draw_metrics_panel(self.axes_metrics, self.evolution, m, topo)
            self.canvas_metrics.draw_idle()

    def creer_onglet_metriques_graphs(self):
        """Onglet Métriques de Performance : figure matplotlib intégrée (8 sous-graphiques)."""
        f = self.onglet_metriques
        ttk.Label(f, text="GMPD Simulation - Performance Metrics (embedded matplotlib)", font=("Segoe UI", 12, "bold")).pack(anchor=tk.W, pady=(0, 8))
        if not (HAS_MATPLOTLIB and HAS_EMBEDDED_VIZ):
            ttk.Label(f, text="Install matplotlib and run from the GMPD folder to display embedded metrics.", font=("Segoe UI", 10), foreground="gray").pack(pady=20)
            self.fig_metrics = self.axes_metrics = self.canvas_metrics = None
            return
        self.fig_metrics, self.axes_metrics = create_figure_metrics(figsize=(12, 8))
        self.canvas_metrics = FigureCanvasTkAgg(self.fig_metrics, master=f)
        self.canvas_metrics.get_tk_widget().pack(fill=tk.BOTH, expand=True, pady=4)
        draw_metrics_panel(self.axes_metrics, [], None, None)
        self.canvas_metrics.draw_idle()
    
    def creer_onglet_comparaison(self):
        """Onglet comparaison GMPD vs LoRaWAN+DS-C (résultats sous forme de tableau)."""
        f = self.onglet_compare
        ttk.Label(f, text="Results: GMPD vs LoRaWAN+DS-C", font=("Segoe UI", 12, "bold")).pack(anchor=tk.W, pady=(0, 8))
        ttk.Label(
            f,
            text="Multi-node study (10–100 nodes): T_sim HO, T_total HO, and PDR.\n"
                 "Click the button below or use the « Results » menu to generate the table.",
            font=("Segoe UI", 9),
            foreground="gray"
        ).pack(anchor=tk.W, pady=(0, 8))
        # Bouton direct dans l'onglet pour générer la comparaison 10–100 nœuds
        frame_btn = ttk.Frame(f)
        frame_btn.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(
            frame_btn,
            text="Generate comparison 10–100 nodes (T_sim, T_total HO & PDR)",
            command=self._generer_comparaison_multi_noeuds
        ).pack(side=tk.LEFT)
        # Tableau de résultats multi-nœuds
        frame_table = ttk.Frame(f)
        frame_table.pack(fill=tk.BOTH, expand=True, pady=(4, 0))
        self.compare_table = ttk.Treeview(
            frame_table,
            columns=("nodes", "lat_gmpd", "lat_lora", "tot_gmpd", "tot_lora", "pdr_gmpd", "pdr_lora"),
            show="headings",
            height=16,
        )
        self.compare_table.heading("nodes", text="Nodes")
        self.compare_table.heading("lat_gmpd", text="GMPD T_sim HO (ms)")
        self.compare_table.heading("lat_lora", text="LoRaWAN+DS-C T_sim HO (ms)")
        self.compare_table.heading("tot_gmpd", text="GMPD T_total HO (ms)")
        self.compare_table.heading("tot_lora", text="LoRaWAN+DS-C T_total HO (ms)")
        self.compare_table.heading("pdr_gmpd", text="PDR GMPD (%)")
        self.compare_table.heading("pdr_lora", text="PDR LoRaWAN+DS-C (%)")
        self.compare_table.column("nodes", width=60, anchor=tk.CENTER)
        self.compare_table.column("lat_gmpd", width=120, anchor=tk.CENTER)
        self.compare_table.column("lat_lora", width=140, anchor=tk.CENTER)
        self.compare_table.column("tot_gmpd", width=130, anchor=tk.CENTER)
        self.compare_table.column("tot_lora", width=150, anchor=tk.CENTER)
        self.compare_table.column("pdr_gmpd", width=100, anchor=tk.CENTER)
        self.compare_table.column("pdr_lora", width=130, anchor=tk.CENTER)
        scroll = ttk.Scrollbar(frame_table, orient=tk.VERTICAL, command=self.compare_table.yview)
        self.compare_table.configure(yscrollcommand=scroll.set)
        self.compare_table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
    
    def _afficher_comparaison(self, m_gmpd, m_lorawan):
        """(Anciennement) remplissait le tableau de comparaison.
        La partie tableau a été supprimée à la demande de l'utilisateur,
        cette fonction est donc désormais un simple no-op pour garder la compatibilité."""
        return

    def _afficher_comparaison_multi_noeuds(self, analysis):
        """Affiche dans l'onglet Résultats un tableau Latence & PDR vs nombre de nœuds."""
        if not hasattr(self, "compare_table"):
            return
        # Nettoyer l'ancien contenu
        for row in self.compare_table.get_children():
            self.compare_table.delete(row)

        node_counts = analysis.get("node_counts", [])
        g_lat = analysis.get("gmpd_latency", [])
        l_lat = analysis.get("lorawan_latency", [])
        g_tot = analysis.get("gmpd_latency_total", g_lat)
        l_tot = analysis.get("lorawan_latency_total", l_lat)
        g_pdr = analysis.get("gmpd_pdr", [])
        l_pdr = analysis.get("lorawan_pdr", [])

        def fmt(x):
            return f"{x:.2f}" if isinstance(x, (float, int)) else str(x)

        for i, n in enumerate(node_counts):
            lat_g = g_lat[i] if i < len(g_lat) else 0
            lat_l = l_lat[i] if i < len(l_lat) else 0
            tot_g = g_tot[i] if i < len(g_tot) else 0
            tot_l = l_tot[i] if i < len(l_tot) else 0
            pdr_g = g_pdr[i] if i < len(g_pdr) else 0
            pdr_l = l_pdr[i] if i < len(l_pdr) else 0
            self.compare_table.insert(
                "",
                tk.END,
                values=(str(n), fmt(lat_g), fmt(lat_l), fmt(tot_g), fmt(tot_l), fmt(pdr_g), fmt(pdr_l)),
            )
    
    def lancer_simulation(self, force_compare: bool = False):
        try:
            noeuds = int(self.combo_noeuds.get())
            duree = float(self.combo_duree.get())
            runs = int(self.combo_runs.get())
        except (ValueError, tk.TclError):
            messagebox.showerror("Error", "Invalid values.")
            return
        if noeuds < 1 or noeuds > 500:
            messagebox.showerror("Error", "Number of nodes: 1–500.")
            return
        if self.sim_running:
            messagebox.showinfo("Info", "Simulation already running.")
            return

        arch = self.combo_architecture.get()
        # Mode comparaison déclenché soit par le menu Résultats, soit (historiquement) par l'interface.
        compare_mode = force_compare
        baseline = arch == "LoRaWAN+DS-C"
        
        self.sim_running = True
        self.btn_lancer.config(state=tk.DISABLED)
        if compare_mode:
            self.status_var.set(f"Comparison running: GMPD vs LoRaWAN+DS-C ({noeuds} nodes, {duree}s).")
        else:
            self.status_var.set(f"Simulation running: {arch} — {noeuds} nodes, {duree}s.")
        self.evolution = []
        self.current_metrics = None
        self.current_topo = None
        self.current_metrics_lorawan = None
        self._update_embedded_viz(None, None)
        
        def run_one(noeuds_, duree_, baseline_, send_updates):
            import simpy
            from gmpd_network import GMPDNetwork
            step = 5.0
            env = simpy.Environment()
            arch_cfg = self._get_arch_params()
            ns_per_zone = [arch_cfg["ns_z1"], arch_cfg["ns_z2"]]
            network = GMPDNetwork(env, num_nodes=noeuds_, baseline_centralized=baseline_, ns_per_zone=ns_per_zone)
            for ed in network.end_devices:
                env.process(ed.move())
                env.process(ed.transmit(network))
            t = 0.0
            while t < duree_:
                target = min(t + step, duree_)
                env.run(until=target)
                t = target
                if send_updates:
                    try:
                        m = network.get_metrics()
                        topo = network.get_topology_state()
                        self.metrics_queue.put(("update", m, topo))
                    except Exception:
                        pass
            return network.get_metrics()
        
        def run_sim():
            try:
                if compare_mode:
                    # Mode comparaison : exécuter les deux architectures le plus vite possible
                    m_gmpd = run_one(noeuds, duree, False, False)
                    m_lorawan = run_one(noeuds, duree, True, False)
                    self.metrics_queue.put(("done_compare", m_gmpd, m_lorawan))
                else:
                    # Mode normal : simulation "temps réel" (1 seconde simulée ≈ 1 seconde réelle)
                    import simpy
                    import time
                    from gmpd_network import GMPDNetwork
                    step = 5.0
                    env = simpy.Environment()
                    arch_cfg = self._get_arch_params()
                    ns_per_zone = [arch_cfg["ns_z1"], arch_cfg["ns_z2"]]
                    network = GMPDNetwork(env, num_nodes=noeuds, baseline_centralized=baseline, ns_per_zone=ns_per_zone)
                    for ed in network.end_devices:
                        env.process(ed.move())
                        env.process(ed.transmit(network))
                    t = 0.0
                    while t < duree:
                        target = min(t + step, duree)
                        sim_dt = target - t
                        wall_before = time.time()
                        env.run(until=target)
                        t = target
                        try:
                            m = network.get_metrics()
                            topo = network.get_topology_state()
                            self.metrics_queue.put(("update", m, topo))
                        except Exception:
                            pass
                        # Ralentir la boucle pour approximer le temps réel
                        wall_after = time.time()
                        elapsed_wall = wall_after - wall_before
                        sleep_time = sim_dt - elapsed_wall
                        if sleep_time > 0:
                            time.sleep(sleep_time)
                    m = network.get_metrics()
                    topo = network.get_topology_state()
                    self.metrics_queue.put(("done", m, topo))
            except Exception as e:
                self.metrics_queue.put(("error", str(e)))
        
        self.sim_thread = threading.Thread(target=run_sim, daemon=True)
        self.sim_thread.start()
        self._poll_metrics()
    
    def _poll_metrics(self):
        try:
            while True:
                msg = self.metrics_queue.get_nowait()
                if msg[0] == "update":
                    m, topo = msg[1], msg[2]
                    self.current_metrics, self.current_topo = m, topo
                    self.evolution.append(m)
                    self._update_embedded_viz(m, topo)
                elif msg[0] == "done":
                    m, topo = msg[1], msg[2]
                    self.current_metrics, self.current_topo = m, topo
                    self.evolution.append(m)
                    self._update_embedded_viz(m, topo)
                    self.after(0, lambda: self._sim_finished(compare=False))
                    return
                elif msg[0] == "done_compare":
                    self.current_metrics = msg[1]
                    self.current_metrics_lorawan = msg[2]
                    self._afficher_comparaison(msg[1], msg[2])
                    self.notebook.select(self.onglet_compare)
                    self.after(0, lambda: self._sim_finished(compare=True))
                    return
                elif msg[0] == "error":
                    self.after(0, lambda e=msg[1]: messagebox.showerror("Error", e))
                    break
        except queue.Empty:
            pass
        if self.sim_running:
            self.after(200, self._poll_metrics)
    
    def _export_metrics_for_analysis(self, m):
        """Convertit les métriques du simulateur au format attendu par analyze_results."""
        if not m:
            return None
        return {
            'avg_handover_latency_ms': m.get('avg_handover_latency_ms', 0),
            'avg_handover_latency_total_ms': m.get(
                'avg_handover_latency_total_ms',
                m.get('avg_handover_latency_ms', 0),
            ),
            'avg_pdr_percent': m.get('pdr_percent', 0),
            'avg_energy_per_node_mj': m.get('avg_energy_per_node_mj', 0),
            'throughput_bytes_per_sec': m.get('throughput_bytes_per_sec', 0),
            'handover_success_rate_percent': m.get('handover_success_rate_percent', 0),
            'jitter_ms': m.get('jitter_ms', 0),
        }
    
    def _generer_graphiques_jolies(self):
        """Génère les graphiques matplotlib (même style que lancer.bat) dans results/."""
        m_gmpd = self.current_metrics
        m_lorawan = self.current_metrics_lorawan
        if not m_gmpd:
            return
        noeuds = int(m_gmpd.get('num_nodes', 10))
        results = {}
        results[f'GMPD_{noeuds}nodes'] = self._export_metrics_for_analysis(m_gmpd)
        if m_lorawan:
            results[f'LoRaWAN_DS_{noeuds}nodes'] = self._export_metrics_for_analysis(m_lorawan)
        try:
            from analyze_results import analyze_results, plot_results
            import os
            analysis = analyze_results(results)
            out_dir = 'results'
            if not os.path.exists(out_dir):
                os.makedirs(out_dir)
            plot_results(analysis, output_dir=out_dir)
            # Met uniquement le statut en bas, sans popup bloquante
            self.after(0, lambda: self.status_var.set(
                f"Simulation completed. Plots saved in {out_dir}/."
            ))
        except Exception as e:
            self.after(0, lambda: messagebox.showwarning(
                "Plots",
                f"Unable to generate plots: {e}"
            ))
    
    def _sim_finished(self, compare=False):
        self.sim_running = False
        self.btn_lancer.config(state=tk.NORMAL)
        self.status_var.set("Simulation completed. Generating plots...")
        # Générer les graphiques matplotlib comme lancer.bat (en arrière-plan)
        def do_gen():
            self._generer_graphiques_jolies()
        threading.Thread(target=do_gen, daemon=True).start()
    
    def run(self):
        self.mainloop()


if __name__ == "__main__":
    try:
        app = InterfaceSimulation()
        app.run()
    except Exception as e:
        import traceback
        print("Error starting interface:", e)
        traceback.print_exc()
        input("Press Enter to close...")
        sys.exit(1)
