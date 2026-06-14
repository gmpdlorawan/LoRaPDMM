"""
Interface GMPD 100% matplotlib — une seule fenêtre avec widgets intégrés.
Onglets simulés par boutons radio ; topologie et métriques dessinées dans la même figure.
"""

import os
import sys

# S'assurer d'être dans le dossier du script pour les imports (gmpd_network, gmpd_embedded_viz)
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import threading
import queue

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
import matplotlib.widgets as mwidgets
from matplotlib.gridspec import GridSpec

try:
    from gmpd_embedded_viz import (
        draw_topology_static,
        draw_topology_nodes,
        draw_stats_panel,
        draw_metrics_panel,
    )
    HAS_VIZ = True
except ImportError:
    HAS_VIZ = False

VALEURS_NOEUDS = [10, 20, 40, 80, 100]
DUREES = [60, 180, 300, 600]
RUNS = [1, 2, 3, 5, 10]
ARCHITECTURES = ["GMPD", "LoRaWAN+DS-C", "Compare"]

# Zone de contenu à droite (left, bottom, right, top en fraction de figure)
CONTENT_RECT = [0.28, 0.06, 0.97, 0.94]


def run_simulation_thread(app, noeuds, duree, baseline, compare_mode, send_updates):
    """Lance une simulation dans un thread et envoie les métriques dans app.metrics_queue."""
    try:
        import simpy
        from gmpd_network import GMPDNetwork
        step = 5.0
        env = simpy.Environment()
        network = GMPDNetwork(env, num_nodes=noeuds, baseline_centralized=baseline)
        for ed in network.end_devices:
            env.process(ed.move())
            env.process(ed.transmit(network))
        t = 0.0
        while t < duree:
            target = min(t + step, duree)
            env.run(until=target)
            t = target
            if send_updates:
                try:
                    m = network.get_metrics()
                    topo = network.get_topology_state()
                    app.metrics_queue.put(("update", m, topo))
                except Exception:
                    pass
        m = network.get_metrics()
        topo = network.get_topology_state()
        app.metrics_queue.put(("done", m, topo))
    except Exception as e:
        app.metrics_queue.put(("error", str(e)))


def run_compare_thread(app, noeuds, duree):
    """Lance GMPD puis LoRaWAN+DS-C et envoie les deux métriques."""
    try:
        import simpy
        from gmpd_network import GMPDNetwork
        step = 5.0
        # GMPD
        env = simpy.Environment()
        network = GMPDNetwork(env, num_nodes=noeuds, baseline_centralized=False)
        for ed in network.end_devices:
            env.process(ed.move())
            env.process(ed.transmit(network))
        env.run(until=duree)
        m_gmpd = network.get_metrics()
        # LoRaWAN+DS-C
        env2 = simpy.Environment()
        network2 = GMPDNetwork(env2, num_nodes=noeuds, baseline_centralized=True)
        for ed in network2.end_devices:
            env2.process(ed.move())
            env2.process(ed.transmit(network2))
        env2.run(until=duree)
        m_lorawan = network2.get_metrics()
        app.metrics_queue.put(("done_compare", m_gmpd, m_lorawan))
    except Exception as e:
        app.metrics_queue.put(("error", str(e)))


class InterfaceMatplotlib:
    def __init__(self):
        self.metrics_queue = queue.Queue()
        self.sim_running = False
        self.evolution = []
        self.current_metrics = None
        self.current_topo = None
        self.current_metrics_lorawan = None
        self.content_axes = []
        self.content_gs = None
        # Indices sélectionnés (0-based)
        self.noeuds_idx = 0
        self.duree_idx = 1
        self.runs_idx = 2
        self.arch_idx = 0
        self.tab_idx = 0  # 0=Paramètres, 1=Topologie, 2=Métriques, 3=Comparaison
        self.fig = None
        self.ax_topo = None
        self.ax_stats = None
        self.axes_metrics = None

    def _clear_content(self):
        """Supprime tous les axes de la zone contenu."""
        for ax in self.content_axes:
            try:
                if ax.figure is not None:
                    ax.remove()
            except Exception:
                pass
        self.content_axes = []
        self.content_gs = None
        self.ax_topo = None
        self.ax_stats = None
        self.axes_metrics = None

    def _draw_content(self):
        """Redessine la zone contenu selon l'onglet actif."""
        if self.fig is None:
            return
        self._clear_content()
        l, b, r, t = CONTENT_RECT
        if self.tab_idx == 0:
            # Paramètres : texte d'aide
            gs = self.fig.add_gridspec(1, 1, left=l, bottom=b, right=r, top=t)
            ax = self.fig.add_subplot(gs[0, 0])
            ax.axis("off")
            ax.text(0.5, 0.7, "Select parameters on the left,\nthen click « Run simulation ».",
                    ha="center", va="center", fontsize=14, transform=ax.transAxes)
            ax.text(0.5, 0.4, f"Nodes: {VALEURS_NOEUDS[self.noeuds_idx]}  |  Duration: {DUREES[self.duree_idx]}s  |  Runs: {RUNS[self.runs_idx]}  |  {ARCHITECTURES[self.arch_idx]}",
                    ha="center", va="center", fontsize=11, transform=ax.transAxes)
            self.content_axes = [ax]
        elif self.tab_idx == 1 and HAS_VIZ:
            # Topologie : 2 axes (topo | stats)
            gs = self.fig.add_gridspec(1, 2, left=l, bottom=b, right=r, top=t, width_ratios=[2.2, 1], wspace=0.08)
            self.ax_topo = self.fig.add_subplot(gs[0, 0])
            self.ax_stats = self.fig.add_subplot(gs[0, 1])
            self.ax_topo.set_xlim(0, 1500)
            self.ax_topo.set_ylim(0, 1500)
            self.ax_topo.set_aspect("equal")
            self.ax_stats.axis("off")
            draw_topology_static(self.ax_topo)
            draw_topology_nodes(self.ax_topo, self.current_topo)
            draw_stats_panel(self.ax_stats, self.current_metrics)
            self.content_axes = [self.ax_topo, self.ax_stats]
            self.content_gs = gs
        elif self.tab_idx == 2 and HAS_VIZ:
            # Métriques : 4x2
            gs = self.fig.add_gridspec(4, 2, left=l, bottom=b, right=r, top=t, hspace=0.45, wspace=0.28)
            self.axes_metrics = {}
            for i, name in enumerate(["latency", "pdr", "energy", "throughput", "ho_success", "jitter", "handovers", "load"]):
                row, col = i // 2, i % 2
                self.axes_metrics[name] = self.fig.add_subplot(gs[row, col])
            draw_metrics_panel(self.axes_metrics, self.evolution, self.current_metrics, self.current_topo)
            self.content_axes = list(self.axes_metrics.values())
            self.content_gs = gs
        elif self.tab_idx == 3:
            # Comparaison : tableau texte
            gs = self.fig.add_gridspec(1, 1, left=l, bottom=b, right=r, top=t)
            ax = self.fig.add_subplot(gs[0, 0])
            ax.axis("off")
            mg = self.current_metrics
            ml = self.current_metrics_lorawan
            if mg and ml:
                rows = [
                    ("Total latency T_total HO (ms)", mg.get("avg_handover_latency_total_ms", mg.get("avg_handover_latency_ms", 0)),
                     ml.get("avg_handover_latency_total_ms", ml.get("avg_handover_latency_ms", 0))),
                    ("Sim latency T_sim HO (ms)", mg.get("avg_handover_latency_sim_ms", mg.get("avg_handover_latency_ms", 0)),
                     ml.get("avg_handover_latency_sim_ms", ml.get("avg_handover_latency_ms", 0))),
                    ("PDR (%)", mg.get("pdr_percent", 0), ml.get("pdr_percent", 0)),
                    ("Total handovers", mg.get("total_handovers", 0), ml.get("total_handovers", 0)),
                    ("HO success (%)", mg.get("handover_success_rate_percent", 0), ml.get("handover_success_rate_percent", 0)),
                    ("Energy (mJ/node)", mg.get("avg_energy_per_node_mj", 0), ml.get("avg_energy_per_node_mj", 0)),
                ]
                txt = "GMPD vs LoRaWAN+DS-C\n\n"
                txt += "Metric                | GMPD      | LoRaWAN+DS-C\n"
                txt += "-" * 50 + "\n"
                for label, vg, vl in rows:
                    txt += f"{label:<22} | {vg:<9.2f} | {vl:.2f}\n"
                ax.text(0.5, 0.5, txt, ha="center", va="center", fontsize=10, family="monospace", transform=ax.transAxes)
            else:
                ax.text(0.5, 0.5, "Select « Compare » and run a simulation\nto display the comparison table.",
                        ha="center", va="center", fontsize=12, transform=ax.transAxes)
            self.content_axes = [ax]
        else:
            gs = self.fig.add_gridspec(1, 1, left=l, bottom=b, right=r, top=t)
            ax = self.fig.add_subplot(gs[0, 0])
            ax.axis("off")
            if self.tab_idx == 1 and not HAS_VIZ:
                ax.text(0.5, 0.5, "Module gmpd_embedded_viz not found.\nRun from the GMPD project folder.", ha="center", va="center", fontsize=12, transform=ax.transAxes)
            else:
                ax.text(0.5, 0.5, "Content not available.", ha="center", va="center", fontsize=12, transform=ax.transAxes)
            self.content_axes = [ax]
        self.fig.canvas.draw_idle()

    def _on_tab(self, label):
        tab_map = {"Parameters": 0, "Topology": 1, "Metrics": 2, "Comparison": 3}
        self.tab_idx = tab_map.get(label, 0)
        self._draw_content()

    def _on_noeuds(self, label):
        self.noeuds_idx = VALEURS_NOEUDS.index(int(label))
        self._draw_content()

    def _on_duree(self, label):
        self.duree_idx = DUREES.index(int(label))
        self._draw_content()

    def _on_runs(self, label):
        self.runs_idx = RUNS.index(int(label))
        self._draw_content()

    def _on_arch(self, label):
        self.arch_idx = ARCHITECTURES.index(label)
        self._draw_content()

    def _on_lancer(self, event):
        if self.sim_running:
            return
        noeuds = VALEURS_NOEUDS[self.noeuds_idx]
        duree = DUREES[self.duree_idx]
        runs = RUNS[self.runs_idx]
        compare_mode = self.arch_idx == 2
        baseline = self.arch_idx == 1
        self.sim_running = True
        self.evolution = []
        self.current_metrics = None
        self.current_topo = None
        self.current_metrics_lorawan = None
        self._draw_content()
        if compare_mode:
            threading.Thread(target=run_compare_thread, args=(self, noeuds, duree), daemon=True).start()
        else:
            threading.Thread(target=run_simulation_thread, args=(self, noeuds, duree, baseline, False, True), daemon=True).start()

    def _poll(self):
        """Vérifie la file des métriques et met à jour l'affichage (appelé par timer)."""
        try:
            while True:
                msg = self.metrics_queue.get_nowait()
                if msg[0] == "update":
                    m, topo = msg[1], msg[2]
                    self.current_metrics, self.current_topo = m, topo
                    self.evolution.append(m)
                elif msg[0] == "done":
                    m, topo = msg[1], msg[2]
                    self.current_metrics, self.current_topo = m, topo
                    self.evolution.append(m)
                    self.sim_running = False
                elif msg[0] == "done_compare":
                    self.current_metrics = msg[1]
                    self.current_metrics_lorawan = msg[2]
                    self.sim_running = False
                    self.tab_idx = 3
                elif msg[0] == "error":
                    self.sim_running = False
                    plt.figtext(0.5, 0.02, f"Error: {msg[1]}", ha="center", fontsize=9, color="red")
                self._draw_content()
        except queue.Empty:
            pass
        if self.fig and plt.fignum_exists(self.fig.number):
            self.fig.canvas.manager.set_window_title(
                "GMPD — " + ("Simulation running..." if self.sim_running else "Ready")
            )
            self._timer = self.fig.canvas.new_timer(interval=300)
            self._timer.single_shot = True
            self._timer.add_callback(self._poll)
            self._timer.start()

    def run(self):
        self.fig = plt.figure(figsize=(14, 8))
        self.fig.patch.set_facecolor("#f8f9fa")
        self.fig.canvas.manager.set_window_title("GMPD Simulation — matplotlib interface")
        # Left panel: controls
        gs_left = GridSpec(6, 1, left=0.02, bottom=0.08, top=0.94, right=0.26, hspace=0.22)
        ax_tab = self.fig.add_subplot(gs_left[0, 0])
        ax_tab.set_title("Tab", fontsize=10, fontweight="bold")
        r_tab = mwidgets.RadioButtons(ax_tab, ("Parameters", "Topology", "Metrics", "Comparison"), active=0)
        r_tab.on_clicked(self._on_tab)
        ax_noeuds = self.fig.add_subplot(gs_left[1, 0])
        ax_noeuds.set_title("Nodes", fontsize=10, fontweight="bold")
        r_noeuds = mwidgets.RadioButtons(ax_noeuds, [str(n) for n in VALEURS_NOEUDS], active=0)
        r_noeuds.on_clicked(self._on_noeuds)
        ax_duree = self.fig.add_subplot(gs_left[2, 0])
        ax_duree.set_title("Duration (s)", fontsize=10, fontweight="bold")
        r_duree = mwidgets.RadioButtons(ax_duree, [str(d) for d in DUREES], active=1)
        r_duree.on_clicked(self._on_duree)
        ax_runs = self.fig.add_subplot(gs_left[3, 0])
        ax_runs.set_title("Runs", fontsize=10, fontweight="bold")
        r_runs = mwidgets.RadioButtons(ax_runs, [str(r) for r in RUNS], active=2)
        r_runs.on_clicked(self._on_runs)
        ax_arch = self.fig.add_subplot(gs_left[4, 0])
        ax_arch.set_title("Architecture", fontsize=10, fontweight="bold")
        r_arch = mwidgets.RadioButtons(ax_arch, ARCHITECTURES, active=0)
        r_arch.on_clicked(self._on_arch)
        ax_btn = self.fig.add_subplot(gs_left[5, 0])
        btn = mwidgets.Button(ax_btn, "Run simulation", color="#4CAF50", hovercolor="#66BB6A")
        btn.on_clicked(self._on_lancer)
        # Contenu à droite
        self._draw_content()
        self._timer = self.fig.canvas.new_timer(interval=300)
        self._timer.single_shot = True
        self._timer.add_callback(self._poll)
        self._timer.start()
        plt.show()


if __name__ == "__main__":
    try:
        app = InterfaceMatplotlib()
        app.run()
    except Exception as e:
        import traceback
        print("Error:", e)
        traceback.print_exc()
        input("Press Enter to close...")
        sys.exit(1)
