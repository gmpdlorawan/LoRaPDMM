"""
Visualisation GMPD embeddable (matplotlib Figure pour intégration dans tkinter).
Même rendu que visualisation_temps_reel.py mais sans fenêtres séparées.
"""

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle, Circle, Polygon, FancyBboxPatch, Ellipse
from matplotlib.gridspec import GridSpec


def create_figure_topology(figsize=(16, 8.5)):
    """Crée la figure topologie + panneau stats (pour intégration tkinter)."""
    fig = Figure(figsize=figsize, dpi=100)
    # Marges réduites pour agrandir au maximum la zone de tracé, en largeur ET hauteur
    fig.subplots_adjust(bottom=0.05, left=0.04, right=0.99, top=0.97)
    # Topologie et stats toutes deux légèrement agrandies
    gs = fig.add_gridspec(1, 2, width_ratios=[3.0, 1.6], wspace=0.05)
    ax_topo = fig.add_subplot(gs[0, 0])
    ax_stats = fig.add_subplot(gs[0, 1])
    ax_topo.set_xlim(0, 1500)
    ax_topo.set_ylim(0, 1500)
    ax_topo.set_aspect('equal')
    ax_topo.set_title('Network Topology - Real-Time Mobility', fontweight='bold')
    ax_topo.set_xlabel('Position X (m)', fontsize=10)
    ax_topo.set_ylabel('Position Y (m)', fontsize=10)
    ax_topo.grid(True, alpha=0.3)
    ax_stats.axis('off')
    draw_topology_static(ax_topo)
    return fig, ax_topo, ax_stats


def draw_topology_static(ax, arch=None):
    """Dessine la topologie statique (zones, GW, NS, DS, CS).

    arch peut contenir des paramètres par zone, par ex.:
    {
        'gw_z1': 2, 'gw_z2': 1,
        'ns_z1': 2, 'ns_z2': 1,
        'ds_z1': 1, 'ds_z2': 1,
    }
    """
    # Paramètres par défaut (topologie de base : 2 GW/NS en zone 1, 1 GW/NS en zone 2, 1 DS par zone)
    if arch is None:
        gw_z1 = 2
        gw_z2 = 1
        ns_z1 = 2
        ns_z2 = 1
        ds_z1 = 1
        ds_z2 = 1
    else:
        gw_z1 = int(arch.get('gw_z1', 2))
        gw_z2 = int(arch.get('gw_z2', 1))
        ns_z1 = int(arch.get('ns_z1', 2))
        ns_z2 = int(arch.get('ns_z2', 1))
        ds_z1 = int(arch.get('ds_z1', 1))
        ds_z2 = int(arch.get('ds_z2', 1))
        # Sécuriser les bornes
        gw_z1 = max(0, min(2, gw_z1))
        gw_z2 = max(0, min(1, gw_z2))
        ns_z1 = max(0, min(2, ns_z1))
        ns_z2 = max(0, min(1, ns_z2))
        ds_z1 = max(0, min(1, ds_z1))
        ds_z2 = max(0, min(1, ds_z2))

    ax.clear()
    ax.set_xlim(0, 1500)
    ax.set_ylim(0, 1500)
    ax.set_aspect('equal')
    ax.set_title('Network Topology - Real-Time Mobility', fontweight='bold')
    ax.set_xlabel('Position X (m)', fontsize=10)
    ax.set_ylabel('Position Y (m)', fontsize=10)
    ax.grid(True, alpha=0.3)
    # Zones
    zone1 = Rectangle((0, 0), 750, 1500, linewidth=1.5, edgecolor='#4A90E2', facecolor='#E3F2FD', alpha=0.3)
    zone2 = Rectangle((750, 0), 750, 1500, linewidth=1.5, edgecolor='#E57373', facecolor='#FFEBEE', alpha=0.3)
    ax.add_patch(zone1)
    ax.add_patch(zone2)
    # Gateways : indices 0-1 = zone 1, indice 2 = zone 2
    gw_positions = [(150, 750), (300, 750), (1050, 750)]
    gw_labels, gw_colors = ['GW1', 'GW2', 'GW3'], ['#64B5F6', '#64B5F6', '#EF5350']
    gw_z1_drawn = gw_z2_drawn = 0
    for idx, (pos, label, color) in enumerate(zip(gw_positions, gw_labels, gw_colors)):
        zone = 1 if idx < 2 else 2
        if zone == 1:
            if gw_z1_drawn >= gw_z1:
                continue
            gw_z1_drawn += 1
        else:
            if gw_z2_drawn >= gw_z2:
                continue
            gw_z2_drawn += 1
        ax.add_patch(Circle(pos, 150, color=color, alpha=0.15))
        x, y = pos[0], pos[1]
        ax.add_patch(Rectangle((x-8, y-15), 16, 30, facecolor=color, alpha=0.9, edgecolor='#333', linewidth=2, zorder=5))
        ax.add_patch(Polygon([(x, y+20), (x-6, y+5), (x+6, y+5)], facecolor='#333', alpha=0.9, edgecolor='#333', linewidth=2, zorder=6))
        ax.plot([x-4, x+4], [y+18, y+18], color='#FFF', linewidth=2, zorder=7)
        ax.text(x, y + 180, label, ha='center', va='bottom', fontsize=10, fontweight='bold', color='#333', bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.9, edgecolor=color))
    # Network Servers : indices 0-1 = zone 1, indice 2 = zone 2
    ns_positions = [(225, 450), (375, 450), (1125, 450)]
    ns_labels, ns_colors = ['NS1', 'NS2', 'NS3'], ['#42A5F5', '#42A5F5', '#E57373']
    ns_z1_drawn = ns_z2_drawn = 0
    for idx, (pos, label, color) in enumerate(zip(ns_positions, ns_labels, ns_colors)):
        zone = 1 if idx < 2 else 2
        if zone == 1:
            if ns_z1_drawn >= ns_z1:
                continue
            ns_z1_drawn += 1
        else:
            if ns_z2_drawn >= ns_z2:
                continue
            ns_z2_drawn += 1
        x, y = pos[0], pos[1]
        ax.add_patch(FancyBboxPatch((x-22, y-30), 44, 60, boxstyle="round,pad=2", facecolor=color, alpha=0.95, edgecolor='#333', linewidth=2.5, zorder=6))
        for i in range(4):
            rack_y = y - 20 + i * 12
            ax.add_patch(FancyBboxPatch((x-18, rack_y-4), 36, 8, boxstyle="round,pad=1", facecolor='#FFF', alpha=0.7, edgecolor='#333', linewidth=1.2, zorder=7))
        ax.plot(x+16, y+20, 'o', color='#4CAF50', markersize=7, zorder=9)
        ax.text(x, y + 50, label, ha='center', va='bottom', fontsize=11, fontweight='bold', color='#333', bbox=dict(boxstyle='round,pad=0.4', facecolor='white', alpha=0.95, edgecolor=color, linewidth=2))
    # DS : indice 0 = zone 1, indice 1 = zone 2
    ds_positions = [(375, 300), (1125, 300)]
    ds_labels, ds_colors = ['DS1', 'DS2'], ['#5C6BC0', '#C62828']
    for idx, (pos, label, color) in enumerate(zip(ds_positions, ds_labels, ds_colors)):
        zone = 1 if idx == 0 else 2
        if zone == 1 and ds_z1 <= 0:
            continue
        if zone == 2 and ds_z2 <= 0:
            continue
        x, y = pos[0], pos[1]
        ax.add_patch(FancyBboxPatch((x-30, y-20), 60, 40, boxstyle="round,pad=3", facecolor=color, alpha=0.95, edgecolor='#333', linewidth=2.5, zorder=7))
        db_y = y - 50
        ax.add_patch(Ellipse((x, db_y), 35, 12, facecolor='#2196F3', alpha=0.9, edgecolor='#333', linewidth=2, zorder=8))
        ax.add_patch(Rectangle((x-17, db_y-18), 34, 18, facecolor='#2196F3', alpha=0.9, edgecolor='#333', linewidth=2, zorder=8))
        ax.plot([x, x], [y-20, db_y+6], color='#333', linewidth=2, zorder=7)
        ax.text(x, y + 50, label, ha='center', va='bottom', fontsize=12, fontweight='bold', color='white', bbox=dict(boxstyle='round,pad=0.5', facecolor=color, alpha=0.95, edgecolor='#333', linewidth=2))
    # CS
    x, y = 750, 150
    ax.add_patch(FancyBboxPatch((x-40, y-25), 80, 50, boxstyle="round,pad=4", facecolor='#7B1FA2', alpha=0.95, edgecolor='#333', linewidth=3, zorder=8))
    ax.text(x, y + 60, 'CS', ha='center', va='bottom', fontsize=13, fontweight='bold', color='white', bbox=dict(boxstyle='round,pad=0.6', facecolor='#7B1FA2', alpha=0.95, edgecolor='#333', linewidth=2.5))
    # Aucune légende globale : la signification des éléments est donnée dans le texte du rapport / interface.


def draw_topology_nodes(ax, topo):
    """Dessine les nœuds sur la topologie."""
    if not topo or 'nodes' not in topo:
        return
    xs, ys, colors = [], [], []
    for n in topo['nodes']:
        xs.append(n['x'])
        ys.append(n['y'])
        colors.append('#64B5F6' if n.get('zone', 1) == 1 else '#EF5350')
    if xs:
        ax.scatter(xs, ys, c=colors, s=80, edgecolors='#333', linewidths=1.5, zorder=10)
        for n in topo['nodes']:
            if len(topo['nodes']) <= 25:
                ax.text(
                    n['x'],
                    n['y'] - 25,
                    f"N{n['id']}",
                    ha='center',
                    va='top',
                    fontsize=8,
                    fontweight='bold',
                    color='#333',
                    bbox=dict(boxstyle='round,pad=0.2', facecolor='white', alpha=0.9, edgecolor=colors[0]),
                )


def draw_stats_panel(ax, m):
    """Dessine le panneau STATISTIQUES EN TEMPS RÉEL."""
    ax.clear()
    ax.axis('off')
    if not m:
        ax.text(0.5, 0.5, 'Start a simulation', ha='center', va='center', transform=ax.transAxes, fontsize=12)
        return
    ax.add_patch(Rectangle((0, 0), 1, 1, transform=ax.transAxes, facecolor='white', alpha=1.0, edgecolor='#2196F3', linewidth=1.8, zorder=0))
    ax.text(0.5, 0.96, 'REAL-TIME STATISTICS', fontsize=10, fontweight='bold', color='#1976D2', ha='center', va='top', transform=ax.transAxes,
            bbox=dict(boxstyle='round,pad=0.4', facecolor='white', alpha=1.0, edgecolor='#1976D2', linewidth=1.8))
    y_pos, lh = 0.88, 0.055
    # Général
    ax.add_patch(Rectangle((0.03, y_pos-0.015), 0.015, 0.015, transform=ax.transAxes, facecolor='#1976D2', edgecolor='#1976D2', zorder=2))
    ax.text(0.06, y_pos, 'GENERAL', fontsize=9, fontweight='bold', color='#1976D2', transform=ax.transAxes, ha='left', va='top')
    y_pos -= lh * 1.3
    ax.text(0.05, y_pos, f"Time: {m.get('simulation_time_s', 0):.1f}s", fontsize=8.5, color='#424242', transform=ax.transAxes, ha='left', va='top')
    y_pos -= lh
    ax.text(0.05, y_pos, f"Nodes: {m.get('num_nodes', 0)}", fontsize=8.5, color='#424242', transform=ax.transAxes, ha='left', va='top')
    y_pos -= lh
    ax.text(0.05, y_pos, f"Packets: {m.get('packets_sent', 0)} → {m.get('packets_received', 0)}", fontsize=8.5, color='#424242', transform=ax.transAxes, ha='left', va='top')
    y_pos -= lh
    ax.text(0.05, y_pos, f"PDR: {m.get('pdr_percent', 0):.2f}%", fontsize=8.5, color='#2E7D32', fontweight='bold', transform=ax.transAxes, ha='left', va='top')
    # Handover
    y_pos = 0.88
    ax.add_patch(Rectangle((0.53, y_pos-0.015), 0.015, 0.015, transform=ax.transAxes, facecolor='#7B1FA2', edgecolor='#7B1FA2', zorder=2))
    ax.text(0.56, y_pos, 'HANDOVER', fontsize=9, fontweight='bold', color='#7B1FA2', transform=ax.transAxes, ha='left', va='top')
    y_pos -= lh * 1.3
    ax.text(0.53, y_pos, f"Total: {m.get('total_handovers', 0)}", fontsize=8.5, color='#424242', transform=ax.transAxes, ha='left', va='top')
    y_pos -= lh
    ax.text(0.53, y_pos, f"Intra-DS: {m.get('intra_ds_handovers', 0)} | Inter-DS: {m.get('inter_ds_handovers', 0)}", fontsize=8.5, color='#424242', transform=ax.transAxes, ha='left', va='top')
    y_pos -= lh
    ax.text(0.53, y_pos, f"Total latency: {m.get('avg_handover_latency_total_ms', m.get('avg_handover_latency_ms', 0)):.2f}ms", fontsize=8.5, color='#1976D2', fontweight='bold', transform=ax.transAxes, ha='left', va='top')
    y_pos -= 0.025
    ax.text(0.53, y_pos, f"Sim latency: {m.get('avg_handover_latency_sim_ms', m.get('avg_handover_latency_ms', 0)):.2f}ms | RX: {m.get('avg_rx_wait_ms', 0):.2f}ms", fontsize=7.5, color='#1976D2', transform=ax.transAxes, ha='left', va='top')
    y_pos -= lh
    ax.text(0.53, y_pos, f"Jitter: {m.get('jitter_ms', 0):.2f}ms | Success: {m.get('handover_success_rate_percent', 0):.1f}%", fontsize=8.5, color='#424242', transform=ax.transAxes, ha='left', va='top')
    # Energy
    y_pos_left = 0.55
    ax.add_patch(Rectangle((0.03, y_pos_left-0.015), 0.015, 0.015, transform=ax.transAxes, facecolor='#9C27B0', edgecolor='#9C27B0', zorder=2))
    ax.text(0.06, y_pos_left, 'ENERGY & PERFORMANCE', fontsize=9, fontweight='bold', color='#9C27B0', transform=ax.transAxes, ha='left', va='top')
    y_pos_left -= lh * 1.3
    ax.text(0.05, y_pos_left, f"Energy: {m.get('avg_energy_per_node_mj', 0):.2f} mJ/node", fontsize=8.5, color='#9C27B0', transform=ax.transAxes, ha='left', va='top')
    y_pos_left -= lh
    ax.text(0.05, y_pos_left, f"Throughput: {m.get('throughput_bytes_per_sec', 0):.1f} B/s", fontsize=8.5, color='#00BCD4', transform=ax.transAxes, ha='left', va='top')
    # Mobilité
    ax.add_patch(Rectangle((0.53, y_pos_left-0.015), 0.015, 0.015, transform=ax.transAxes, facecolor='#FF9800', edgecolor='#FF9800', zorder=2))
    ax.text(0.56, y_pos_left, 'MOBILITY', fontsize=9, fontweight='bold', color='#FF9800', transform=ax.transAxes, ha='left', va='top')
    y_pos_left -= lh * 1.3
    ax.text(0.53, y_pos_left, f"In motion: {m.get('nodes_in_motion', 0)}/{m.get('num_nodes', 0)}", fontsize=8.5, color='#424242', transform=ax.transAxes, ha='left', va='top')
    y_pos_left -= lh
    ax.text(0.53, y_pos_left, f"Speed: {m.get('avg_speed_m_s', 0):.2f} m/s | Distance: {m.get('total_distance_traveled_m', 0):.1f}m", fontsize=8.5, color='#424242', transform=ax.transAxes, ha='left', va='top')
    # Server load
    y_pos_left = 0.25
    ax.add_patch(Rectangle((0.03, y_pos_left-0.015), 0.015, 0.015, transform=ax.transAxes, facecolor='#D32F2F', edgecolor='#D32F2F', zorder=2))
    ax.text(0.06, y_pos_left, 'SERVER LOAD', fontsize=9, fontweight='bold', color='#D32F2F', transform=ax.transAxes, ha='left', va='top')
    y_pos_left -= lh * 1.3
    ax.text(0.05, y_pos_left, f"DS: {m.get('avg_ds_load', 0):.1f} (max: {m.get('max_ds_load', 0):.1f})", fontsize=8.5, color='#424242', transform=ax.transAxes, ha='left', va='top')
    y_pos_left -= lh
    ax.text(0.05, y_pos_left, f"NS: {m.get('avg_ns_load', 0):.1f} (max: {m.get('max_ns_load', 0):.1f})", fontsize=8.5, color='#424242', transform=ax.transAxes, ha='left', va='top')


def create_figure_metrics(figsize=(14, 8)):
    """Crée la figure métriques (6 sous-graphiques : uniquement les courbes)."""
    fig = Figure(figsize=figsize, dpi=100)
    gs = fig.add_gridspec(3, 2, hspace=0.5, wspace=0.3)
    axes = {}
    axes['latency'] = fig.add_subplot(gs[0, 0])
    axes['pdr'] = fig.add_subplot(gs[0, 1])
    axes['energy'] = fig.add_subplot(gs[1, 0])
    axes['throughput'] = fig.add_subplot(gs[1, 1])
    axes['ho_success'] = fig.add_subplot(gs[2, 0])
    axes['jitter'] = fig.add_subplot(gs[2, 1])
    fig.suptitle('Real-Time Performance Metrics', fontsize=14, fontweight='bold')
    return fig, axes


def draw_metrics_panel(axes, evolution, m, topo):
    """Met à jour les 6 graphiques de métriques (sans barres en bas)."""
    if not evolution:
        for name, ax in axes.items():
            ax.clear()
            ax.set_title(name, fontweight='bold', fontsize=10)
            ax.axis('on')
        return
    ts = [e['simulation_time_s'] for e in evolution]
    max_t = max(ts) or 1
    colors = {'latency': '#2E86AB', 'pdr': '#2E7D32', 'energy': '#9C27B0', 'throughput': '#00BCD4', 'ho_success': '#CC5500', 'jitter': '#F44336'}
    keys = ['avg_handover_latency_ms', 'pdr_percent', 'avg_energy_per_node_mj', 'throughput_bytes_per_sec', 'handover_success_rate_percent', 'jitter_ms']
    for ax_name, key in zip(['latency', 'pdr', 'energy', 'throughput', 'ho_success', 'jitter'], keys):
        ax = axes[ax_name]
        ax.clear()
        vs = [e.get(key, 0) for e in evolution]
        ax.plot(ts, vs, '-', linewidth=2, color=colors[ax_name], label=key.split('_')[0])
        ax.set_xlim(0, max_t * 1.05)
        ax.grid(True, alpha=0.3)
        ax.set_title(ax_name.replace('_', ' ').title(), fontweight='bold', fontsize=10)
        # Unités sur les axes
        ax.set_xlabel('Time (s)', fontsize=9)
        if ax_name == 'latency':
            ax.set_ylabel('Latency (ms)', fontsize=9)
        elif ax_name == 'pdr':
            ax.set_ylabel('PDR (%)', fontsize=9)
            ax.set_ylim(0, 100)
        elif ax_name == 'energy':
            ax.set_ylabel('Energy (mJ/node)', fontsize=9)
        elif ax_name == 'throughput':
            ax.set_ylabel('Throughput (B/s)', fontsize=9)
        elif ax_name == 'ho_success':
            ax.set_ylabel('HO success (%)', fontsize=9)
            ax.set_ylim(0, 100)
        elif ax_name == 'jitter':
            ax.set_ylabel('Jitter (ms)', fontsize=9)
        ax.legend(fontsize=8)
    # Plus de graphiques en barres ici : la charge serveurs et la répartition des handovers
    # sont déjà visibles dans le panneau de statistiques en temps réel.
