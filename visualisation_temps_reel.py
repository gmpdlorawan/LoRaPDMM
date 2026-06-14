"""
Visualisation en temps réel de la simulation GMPD
Affiche l'architecture, les nœuds, les handovers et les métriques en direct
"""

import simpy
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.patches import Circle, Rectangle, FancyBboxPatch, Polygon, RegularPolygon, Ellipse
from matplotlib.collections import LineCollection
import random
from gmpd_network import GMPDNetwork, EndDevice, NodePosition
import time
from collections import deque


class RealTimeVisualization:
    """Visualisation en temps réel de la simulation GMPD"""
    
    def __init__(self, network: GMPDNetwork, update_interval: float = 0.5, duration: float = 600.0):
        self.network = network
        self.update_interval = update_interval
        self.duration = duration
        self.simulation_complete = False
        self.animation = None  # Référence à l'animation pour pouvoir l'arrêter
        
        # Données pour l'historique - Taille augmentée pour toute la durée de simulation
        # Pour une simulation de 600s avec update_interval=0.5s, cela fait 1200 points
        max_history_size = int(duration / update_interval) + 100  # Marge supplémentaire
        self.time_history = deque(maxlen=max_history_size)
        self.latency_history = deque(maxlen=max_history_size)
        self.pdr_history = deque(maxlen=max_history_size)
        self.handover_count_history = deque(maxlen=max_history_size)
        self.energy_history = deque(maxlen=max_history_size)  # Nouveau
        self.throughput_history = deque(maxlen=max_history_size)  # Nouveau
        self.ho_success_history = deque(maxlen=max_history_size)  # Nouveau
        self.jitter_history = deque(maxlen=max_history_size)  # Nouveau
        
        # Historique des positions pour les trajectoires
        self.node_trajectories = {}  # node_id -> deque de positions
        self.handover_events = []  # Liste des événements de handover pour affichage
        
        # Configuration de la première figure - Topologie (plus large pour accommoder stats à droite)
        self.fig_topology = plt.figure(figsize=(16, 10), num='Network Topology')
        self.fig_topology.suptitle('GMPD Simulation - Network Topology', 
                                   fontsize=16, fontweight='bold')
        # Réduire les marges pour coller les stats à la topologie
        self.fig_topology.subplots_adjust(left=0.05, right=0.95, top=0.95, bottom=0.05)
        
        # Configuration de la deuxième figure - Métriques
        self.fig_metrics = plt.figure(figsize=(18, 12), num='Performance Metrics')
        self.fig_metrics.suptitle('GMPD Simulation - Real-Time Performance Metrics', 
                                  fontsize=16, fontweight='bold')
        
        # Créer les sous-graphiques pour la topologie - Layout horizontal (topologie à gauche, stats à droite)
        # Ratio ajusté pour que les stats soient vraiment collées à la topologie
        gs_topology = self.fig_topology.add_gridspec(1, 2, wspace=0.0, width_ratios=[2.2, 1])
        
        # 1. Vue topologique (grande) - Première figure - Échelle 1500x1500
        self.ax_topology = self.fig_topology.add_subplot(gs_topology[0, 0])
        self.ax_topology.set_xlim(0, 1500)
        self.ax_topology.set_ylim(0, 1500)
        self.ax_topology.set_aspect('equal')  # Échelle 1500x1500 (carré)
        self.ax_topology.set_title('Network Topology - Real-Time Mobility', fontweight='bold')
        self.ax_topology.set_xlabel('Position X (m)', fontsize=10)
        self.ax_topology.set_ylabel('Position Y (m)', fontsize=10)
        self.ax_topology.grid(True, alpha=0.3)
        
        # 2. Statistiques textuelles (à droite de la topologie)
        self.ax_stats = self.fig_topology.add_subplot(gs_topology[0, 1])
        self.ax_stats.axis('off')
        
        # Créer les sous-graphiques pour les métriques - Layout 4x2
        gs_metrics = self.fig_metrics.add_gridspec(4, 2, hspace=1.0, wspace=0.3, 
                                                    height_ratios=[3, 3, 3, 3])
        
        # 3. Graphique de latence (deuxième figure)
        self.ax_latency = self.fig_metrics.add_subplot(gs_metrics[0, 0])
        self.ax_latency.set_title('Handover Latency (ms)', fontweight='bold', fontsize=10, pad=15)
        self.ax_latency.set_xlabel('Time (s)', fontsize=9, labelpad=22)
        self.ax_latency.xaxis.set_label_coords(1.0, -0.25)
        self.ax_latency.set_ylabel('Latency (ms)', fontsize=9, labelpad=5)
        self.ax_latency.grid(True, alpha=0.3)
        self.ax_latency.margins(y=0.08, x=0.05)
        
        # 4. Graphique PDR
        self.ax_pdr = self.fig_metrics.add_subplot(gs_metrics[0, 1])
        self.ax_pdr.set_title('PDR (%)', fontweight='bold', fontsize=10, pad=15)
        self.ax_pdr.set_xlabel('Time (s)', fontsize=9, labelpad=22)
        self.ax_pdr.xaxis.set_label_coords(1.0, -0.25)
        self.ax_pdr.set_ylabel('PDR (%)', fontsize=9, labelpad=5)
        self.ax_pdr.set_ylim(0, 100)
        self.ax_pdr.grid(True, alpha=0.3)
        self.ax_pdr.margins(y=0.08, x=0.05)
        
        # 5. Graphique Consommation Énergétique (Nouveau)
        self.ax_energy = self.fig_metrics.add_subplot(gs_metrics[1, 0])
        self.ax_energy.set_title('Energy (mJ/node)', fontweight='bold', fontsize=10, pad=25)
        self.ax_energy.set_xlabel('Time (s)', fontsize=9, labelpad=22)
        self.ax_energy.xaxis.set_label_coords(1.0, -0.25)
        self.ax_energy.set_ylabel('Energy (mJ)', fontsize=9, labelpad=5)
        self.ax_energy.grid(True, alpha=0.3)
        self.ax_energy.margins(y=0.08, x=0.05)
        
        # 6. Graphique Throughput (Nouveau)
        self.ax_throughput = self.fig_metrics.add_subplot(gs_metrics[1, 1])
        self.ax_throughput.set_title('Throughput (B/s)', fontweight='bold', fontsize=10, pad=25)
        self.ax_throughput.set_xlabel('Time (s)', fontsize=9, labelpad=22)
        self.ax_throughput.xaxis.set_label_coords(1.0, -0.25)
        self.ax_throughput.set_ylabel('Throughput (B/s)', fontsize=9, labelpad=5)
        self.ax_throughput.grid(True, alpha=0.3)
        self.ax_throughput.margins(y=0.08, x=0.05)
        
        # 7. Graphique Taux de Succès Handovers (Nouveau)
        self.ax_ho_success = self.fig_metrics.add_subplot(gs_metrics[2, 0])
        self.ax_ho_success.set_title('HO Success (%)', fontweight='bold', fontsize=10, pad=25)
        self.ax_ho_success.set_xlabel('Time (s)', fontsize=9, labelpad=22)
        self.ax_ho_success.xaxis.set_label_coords(1.0, -0.25)
        self.ax_ho_success.set_ylabel('Success (%)', fontsize=9, labelpad=5)
        self.ax_ho_success.set_ylim(0, 100)
        self.ax_ho_success.grid(True, alpha=0.3)
        self.ax_ho_success.margins(y=0.08, x=0.05)  # Ajouter des marges pour plus d'espace
        
        # 8. Graphique Jitter (Nouveau)
        self.ax_jitter = self.fig_metrics.add_subplot(gs_metrics[2, 1])
        self.ax_jitter.set_title('Jitter (ms)', fontweight='bold', fontsize=10, pad=25)
        self.ax_jitter.set_xlabel('Time (s)', fontsize=9, labelpad=22)
        self.ax_jitter.xaxis.set_label_coords(1.0, -0.25)
        self.ax_jitter.set_ylabel('Jitter (ms)', fontsize=9, labelpad=5)
        self.ax_jitter.grid(True, alpha=0.3)
        self.ax_jitter.margins(y=0.08, x=0.05)  # Ajouter des marges pour plus d'espace
        
        # 9. Graphique nombre de handovers
        self.ax_handovers = self.fig_metrics.add_subplot(gs_metrics[3, 0])
        self.ax_handovers.set_title('Handovers by Zone', fontweight='bold', fontsize=10, pad=25)
        self.ax_handovers.set_ylabel('Nombre', fontsize=9, labelpad=5)
        self.ax_handovers.grid(True, alpha=0.3, axis='y')
        
        # 10. Graphique Charge Serveurs (Nouveau)
        self.ax_load = self.fig_metrics.add_subplot(gs_metrics[3, 1])
        self.ax_load.set_title('Server Load', fontweight='bold', fontsize=10, pad=25)
        self.ax_load.set_ylabel('Charge (nœuds)', fontsize=9, labelpad=5)
        
        # Éléments graphiques
        self.node_scatter = None
        self.gateway_markers = []
        self.zone_rects = []
        self.latency_line = None
        self.pdr_line = None
        self.handover_bars = None
        
        # Initialiser la topologie
        self._init_topology()
    
    def _init_topology(self):
        """Initialise l'affichage de la topologie"""
        
        # Zones avec couleurs plus douces - Échelle 1500x1500
        zone1_rect = Rectangle((0, 0), 750, 1500, 
                               linewidth=1.5, edgecolor='#4A90E2', 
                               facecolor='#E3F2FD', alpha=0.3, label='Zone 1')
        zone2_rect = Rectangle((750, 0), 750, 1500,
                              linewidth=1.5, edgecolor='#E57373',
                              facecolor='#FFEBEE', alpha=0.3, label='Zone 2')
        self.ax_topology.add_patch(zone1_rect)
        self.ax_topology.add_patch(zone2_rect)
        
        # Gateways - Symboles d'antenne simplifiés (tours d'antenne) - Échelle 1500x1500
        gw_positions = [(150, 750), (300, 750), (1050, 750)]  # Milieu vertical (Y=750)
        gw_labels = ['GW1', 'GW2', 'GW3']
        gw_colors = ['#64B5F6', '#64B5F6', '#EF5350']  # Bleu et rouge pastel
        
        for pos, label, color in zip(gw_positions, gw_labels, gw_colors):
            # Zone de couverture
            circle = Circle(pos, 150, color=color, alpha=0.15, label=label)
            self.ax_topology.add_patch(circle)
            
            # Symbole d'antenne simplifié (tour d'antenne)
            x, y = pos[0], pos[1]
            # Base de la tour (rectangle vertical)
            tower_base = Rectangle((x-8, y-15), 16, 30, 
                                 facecolor=color, alpha=0.9, 
                                 edgecolor='#333333', linewidth=2, zorder=5)
            self.ax_topology.add_patch(tower_base)
            # Antenne (triangle pointu au sommet)
            antenna = Polygon([(x, y+20), (x-6, y+5), (x+6, y+5)], 
                            facecolor='#333333', alpha=0.9, 
                            edgecolor='#333333', linewidth=2, zorder=6)
            self.ax_topology.add_patch(antenna)
            # Petite barre horizontale sur l'antenne
            self.ax_topology.plot([x-4, x+4], [y+18, y+18],
                                color='#FFFFFF', linewidth=2, zorder=7)
            
            # Label pour la gateway
            self.ax_topology.text(x, y + 180, label, 
                                 ha='center', va='bottom', fontsize=10,
                                 fontweight='bold', color='#333333',
                                 bbox=dict(boxstyle='round,pad=0.3', 
                                          facecolor='white', alpha=0.9, edgecolor=color))
        
        # Network Servers - Symbole de serveur (rack empilé avec 4 couches) - Échelle 1500x1500
        ns_positions = [(225, 450), (375, 450), (1125, 450)]  # ~1/3 de la hauteur
        ns_labels = ['NS1', 'NS2', 'NS3']
        ns_colors = ['#42A5F5', '#42A5F5', '#E57373']  # Bleu et rouge pastel
        
        for pos, label, color in zip(ns_positions, ns_labels, ns_colors):
            x, y = pos[0], pos[1]
            # Boîtier serveur principal (rectangle plus large)
            server_box = FancyBboxPatch((x-22, y-30), 44, 60, 
                                       boxstyle="round,pad=2", 
                                       facecolor=color, alpha=0.95,
                                       edgecolor='#333333', linewidth=2.5, zorder=6)
            self.ax_topology.add_patch(server_box)
            # 4 racks empilés (comme dans l'image)
            for i in range(4):
                rack_y = y - 20 + i * 12
                # Rack individuel (rectangle avec coins arrondis)
                rack = FancyBboxPatch((x-18, rack_y-4), 36, 8,
                                     boxstyle="round,pad=1",
                                     facecolor='#FFFFFF', alpha=0.7,
                                     edgecolor='#333333', linewidth=1.2, zorder=7)
                self.ax_topology.add_patch(rack)
                # Lignes horizontales dans chaque rack
                self.ax_topology.plot([x-15, x+15], [rack_y, rack_y],
                                     color='#333333', linewidth=1, zorder=8)
            # LED (indicateur actif)
            self.ax_topology.plot(x+16, y+20, 'o', color='#4CAF50', 
                                 markersize=7, zorder=9)
            
            # Label pour le NS
            self.ax_topology.text(x, y + 50, label, 
                                 ha='center', va='bottom', fontsize=11,
                                 fontweight='bold', color='#333333',
                                 bbox=dict(boxstyle='round,pad=0.4', 
                                          facecolor='white', alpha=0.95, 
                                          edgecolor=color, linewidth=2))
        
        # Distribution Servers - Symbole de serveur avec base de données - Échelle 1500x1500
        ds_positions = [(375, 300), (1125, 300)]  # Centrés dans chaque zone
        ds_labels = ['DS1', 'DS2']
        ds_colors = ['#5C6BC0', '#C62828']  # Bleu et rouge plus foncés mais doux
        
        for pos, label, color in zip(ds_positions, ds_labels, ds_colors):
            x, y = pos[0], pos[1]
            # Serveur de distribution (rectangle arrondi plus large)
            ds_box = FancyBboxPatch((x-30, y-20), 60, 40, 
                                   boxstyle="round,pad=3", 
                                   facecolor=color, alpha=0.95,
                                   edgecolor='#333333', linewidth=2.5, zorder=7)
            self.ax_topology.add_patch(ds_box)
            # Lignes horizontales (racks internes)
            for i in range(3):
                self.ax_topology.plot([x-25, x+25], [y-10+i*10, y-10+i*10],
                                     color='#FFFFFF', linewidth=1.5, alpha=0.6, zorder=8)
            # Icône de base de données en dessous (cylindre)
            db_y = y - 50
            # Base de la DB (ellipse)
            db_base = Ellipse((x, db_y), 35, 12, 
                            facecolor='#2196F3', alpha=0.9,
                            edgecolor='#333333', linewidth=2, zorder=8)
            self.ax_topology.add_patch(db_base)
            # Corps de la DB (rectangle)
            db_body = Rectangle((x-17, db_y-18), 34, 18,
                              facecolor='#2196F3', alpha=0.9,
                              edgecolor='#333333', linewidth=2, zorder=8)
            self.ax_topology.add_patch(db_body)
            # Lignes horizontales sur la DB (données)
            for i in range(2):
                self.ax_topology.plot([x-15, x+15], [db_y-12+i*8, db_y-12+i*8],
                                     color='#FFFFFF', linewidth=1, alpha=0.7, zorder=9)
            # Lien entre serveur et DB (ligne)
            self.ax_topology.plot([x, x], [y-20, db_y+6],
                                 color='#333333', linewidth=2, zorder=7)
            
            # Label pour le DS
            self.ax_topology.text(x, y + 50, label, 
                                 ha='center', va='bottom', fontsize=12,
                                 fontweight='bold', color='white',
                                 bbox=dict(boxstyle='round,pad=0.5', 
                                          facecolor=color, alpha=0.95, 
                                          edgecolor='#333333', linewidth=2))
        
        # Central Server - Symbole de contrôleur central avec base de données - Échelle 1500x1500
        cs_pos = (750, 150)  # Au centre de la frontière entre les zones
        x, y = cs_pos[0], cs_pos[1]
        # Serveur central (rectangle arrondi plus grand)
        cs_box = FancyBboxPatch((x-40, y-25), 80, 50, 
                               boxstyle="round,pad=4", 
                               facecolor='#7B1FA2', alpha=0.95,
                               edgecolor='#333333', linewidth=3, zorder=8)
        self.ax_topology.add_patch(cs_box)
        # Lignes horizontales (racks internes)
        for i in range(4):
            self.ax_topology.plot([x-35, x+35], [y-15+i*8, y-15+i*8],
                                 color='#FFFFFF', linewidth=1.5, alpha=0.6, zorder=9)
        # Lignes de réseau (connexions radiales)
        for angle in [0, 45, 90, 135, 180, 225, 270, 315]:
            rad = np.radians(angle)
            self.ax_topology.plot([x, x + 35*np.cos(rad)], 
                                 [y, y + 35*np.sin(rad)],
                                 color='#333333', linewidth=2, 
                                 alpha=0.7, zorder=7)
        # Icône de base de données centrale en dessous (plus grande)
        db_y = y - 60
        # Base de la DB (ellipse)
        db_base = Ellipse((x, db_y), 50, 15, 
                        facecolor='#2196F3', alpha=0.95,
                        edgecolor='#333333', linewidth=2.5, zorder=8)
        self.ax_topology.add_patch(db_base)
        # Corps de la DB (rectangle)
        db_body = Rectangle((x-25, db_y-25), 50, 25,
                          facecolor='#2196F3', alpha=0.95,
                          edgecolor='#333333', linewidth=2.5, zorder=8)
        self.ax_topology.add_patch(db_body)
        # Lignes horizontales sur la DB (données)
        for i in range(3):
            self.ax_topology.plot([x-22, x+22], [db_y-18+i*8, db_y-18+i*8],
                                 color='#FFFFFF', linewidth=1.2, alpha=0.8, zorder=9)
        # Lien entre serveur et DB (ligne)
        self.ax_topology.plot([x, x], [y-25, db_y+12],
                             color='#333333', linewidth=2.5, zorder=7)
        
        # Label pour le CS
        self.ax_topology.text(x, y + 60, 'CS', 
                             ha='center', va='bottom', fontsize=13,
                             fontweight='bold', color='white',
                             bbox=dict(boxstyle='round,pad=0.6', 
                                      facecolor='#7B1FA2', alpha=0.95, 
                                      edgecolor='#333333', linewidth=2.5))
        
        # Légende simplifiée
        from matplotlib.lines import Line2D
        legend_elements = [
            Line2D([0], [0], marker='o', color='w', markerfacecolor='#64B5F6', 
                  markersize=10, label='Zone 1', markeredgecolor='#333333'),
            Line2D([0], [0], marker='o', color='w', markerfacecolor='#EF5350', 
                  markersize=10, label='Zone 2', markeredgecolor='#333333'),
        ]
        self.ax_topology.legend(handles=legend_elements, loc='upper right', fontsize=9)
    
    def update(self, frame):
        """Met à jour la visualisation"""
        current_time = self.network.env.now
        
        # Vérifier si on a atteint la durée de simulation
        if current_time >= self.duration:
            self.simulation_complete = True
            # S'assurer que la simulation s'arrête exactement à la durée
            if self.network.env.now < self.duration:
                self.network.env.run(until=self.duration)
            return []
        
        # Avancer la simulation d'un petit pas, mais ne pas dépasser la durée
        target_time = min(current_time + self.update_interval, self.duration)
        try:
            if self.network.env.now < target_time:
                self.network.env.run(until=target_time)
        except:
            pass
        
        # Vérifier à nouveau après l'avancement
        if self.network.env.now >= self.duration:
            self.simulation_complete = True
            # Arrêter l'animation si elle existe
            if self.animation is not None:
                try:
                    self.animation.event_source.stop()
                    # Forcer la mise à jour finale des deux figures
                    self.fig_topology.canvas.draw()
                    self.fig_metrics.canvas.draw()
                except:
                    pass
            return []
        
        # Mettre à jour la topologie
        self.ax_topology.clear()
        self._init_topology()
        
        # Initialiser les trajectoires si nécessaire
        for ed in self.network.end_devices:
            if ed.device_id not in self.node_trajectories:
                self.node_trajectories[ed.device_id] = deque(maxlen=50)  # Garder 50 dernières positions
        
        # Dessiner les trajectoires (traces de mouvement)
        for node_id, trajectory in self.node_trajectories.items():
            if len(trajectory) > 1:
                traj_x = [pos[0] for pos in trajectory]
                traj_y = [pos[1] for pos in trajectory]
                # Dessiner la trajectoire avec dégradé (plus récent = plus foncé)
                for i in range(len(traj_x) - 1):
                    alpha = 0.08 + (i / len(traj_x)) * 0.2  # Trajectoires plus subtiles
                    self.ax_topology.plot([traj_x[i], traj_x[i+1]], 
                                         [traj_y[i], traj_y[i+1]], 
                                         '#999999', alpha=alpha, linewidth=0.8)
        
        # Dessiner les nœuds avec indicateurs de mouvement
        node_x = []
        node_y = []
        node_colors = []
        node_sizes = []
        node_velocities = []
        
        for ed in self.network.end_devices:
            node_x.append(ed.position.x)
            node_y.append(ed.position.y)
            
            # Couleur selon la zone - couleurs plus douces
            if ed.position.zone_id == 1:
                node_colors.append('#64B5F6')  # Bleu pastel
            else:
                node_colors.append('#EF5350')  # Rouge pastel
            
            # Taille selon la vitesse (plus rapide = plus grand)
            # Calculer la vitesse approximative
            if ed.device_id in self.node_trajectories and len(self.node_trajectories[ed.device_id]) > 0:
                last_pos = self.node_trajectories[ed.device_id][-1]
                if current_time > 0:
                    dx = ed.position.x - last_pos[0]
                    dy = ed.position.y - last_pos[1]
                    dt = current_time - last_pos[2] if len(last_pos) > 2 else 1.0
                    if dt > 0:
                        velocity = np.sqrt(dx**2 + dy**2) / dt
                        node_velocities.append(velocity)
                        node_sizes.append(50 + velocity * 10)  # Taille basée sur vitesse
                    else:
                        node_sizes.append(50)
                        node_velocities.append(0)
                else:
                    node_sizes.append(50)
                    node_velocities.append(0)
            else:
                node_sizes.append(50)
                node_velocities.append(0)
            
            # Ajouter la position actuelle à la trajectoire
            self.node_trajectories[ed.device_id].append((ed.position.x, ed.position.y, current_time))
        
        # Dessiner les nœuds (End Devices) - Symbole de capteur IoT
        if node_x:
            for i, ed in enumerate(self.network.end_devices):
                x, y = ed.position.x, ed.position.y
                # Symbole de capteur IoT (rectangle avec antenne) - comme dans l'image
                sensor_size = max(8, node_sizes[i]/12)
                # Rectangle principal (corps du capteur)
                sensor_body = Rectangle((x-sensor_size/2, y-sensor_size/2), 
                                       sensor_size, sensor_size,
                                       facecolor=node_colors[i], alpha=0.85,
                                       edgecolor='#333333', linewidth=1.5, zorder=10)
                self.ax_topology.add_patch(sensor_body)
                # Antenne (ligne verticale au-dessus)
                antenna_height = sensor_size + 6
                self.ax_topology.plot([x, x], [y + sensor_size/2, y + sensor_size/2 + antenna_height],
                                     color='#333333', linewidth=2, zorder=11)
                # Petite barre horizontale en haut de l'antenne
                self.ax_topology.plot([x-3, x+3], 
                                     [y + sensor_size/2 + antenna_height, y + sensor_size/2 + antenna_height],
                                     color='#333333', linewidth=2, zorder=11)
                # Point central (capteur actif)
                self.ax_topology.plot(x, y, 'o', color='#FFFFFF', 
                                     markersize=4, zorder=12)
                
                # Numéro du nœud
                self.ax_topology.text(x, y - sensor_size/2 - 20, 
                                    f'N{ed.device_id}', 
                                    ha='center', va='top', fontsize=9,
                                    fontweight='bold', color='#333333',
                                    bbox=dict(boxstyle='round,pad=0.3', 
                                             facecolor='white', alpha=0.85, 
                                             edgecolor=node_colors[i], linewidth=1))
            
            # Ajouter des flèches pour montrer la direction de mouvement
            for i, ed in enumerate(self.network.end_devices):
                if ed.device_id in self.node_trajectories and len(self.node_trajectories[ed.device_id]) > 1:
                    traj = list(self.node_trajectories[ed.device_id])
                    if len(traj) >= 2:
                        # Direction basée sur les 2 dernières positions
                        x1, y1 = traj[-2][0], traj[-2][1]
                        x2, y2 = traj[-1][0], traj[-1][1]
                        dx = x2 - x1
                        dy = y2 - y1
                        # Dessiner une flèche si le mouvement est significatif
                        if abs(dx) > 1 or abs(dy) > 1:
                            self.ax_topology.annotate('', xy=(x2, y2), xytext=(x1, y1),
                                                     arrowprops=dict(arrowstyle='->', 
                                                                   color=node_colors[i],
                                                                   lw=1.2, alpha=0.5))
        
        # Afficher les événements de handover récents
        all_handovers = []
        for ds in self.network.distribution_servers:
            all_handovers.extend(ds.handover_metrics)
        all_handovers.extend(self.network.central_server.handover_metrics)
        
        # Afficher les handovers récents (dernières 10 secondes)
        recent_handovers = [h for h in all_handovers 
                           if current_time - h.establishment_time < 10]
        
        for h in recent_handovers:
            # Trouver la position du nœud concerné
            for ed in self.network.end_devices:
                if ed.device_id == h.node_id:
                    # Dessiner un indicateur de handover avec couleur plus douce
                    self.ax_topology.plot(ed.position.x, ed.position.y, 'o', 
                                        markersize=18, color='#FFD54F', 
                                        markeredgecolor='#F57C00', markeredgewidth=2,
                                        alpha=0.8, zorder=15)
                    # Texte indiquant le type de handover
                    ho_type = "Intra" if h.handover_type.value == "intra_DS" else "Inter"
                    self.ax_topology.text(ed.position.x + 25, ed.position.y + 25, 
                                        f'H:{ho_type}', fontsize=9, fontweight='bold',
                                        bbox=dict(boxstyle='round,pad=0.4', 
                                                facecolor='#FFF9C4', alpha=0.9,
                                                edgecolor='#F57C00', linewidth=1.5),
                                        zorder=16, color='#333333')
                    break
        
        # Calculer les métriques
        all_handovers = []
        for ds in self.network.distribution_servers:
            all_handovers.extend(ds.handover_metrics)
        all_handovers.extend(self.network.central_server.handover_metrics)
        
        total_sent = sum(ed.packets_sent for ed in self.network.end_devices)
        pdr = (self.network.app_server_packets_received / total_sent * 100) if total_sent > 0 else 0
        
        latencies = [h.latency for h in all_handovers] if all_handovers else [0]
        avg_latency = np.mean(latencies) if latencies else 0
        jitter = np.std(latencies) if len(latencies) > 1 else 0
        
        # Nouvelles métriques
        total_energy = sum(ed.energy_consumed for ed in self.network.end_devices)
        avg_energy = total_energy / len(self.network.end_devices) if self.network.end_devices else 0
        
        throughput = (self.network.app_server_packets_received * 20) / current_time if current_time > 0 else 0
        
        total_ho_requests = sum(ds.handover_requests for ds in self.network.distribution_servers) + \
                           self.network.central_server.inter_ds_requests
        total_ho_successes = sum(ds.handover_successes for ds in self.network.distribution_servers) + \
                            self.network.central_server.inter_ds_successes
        ho_success_rate = (total_ho_successes / total_ho_requests * 100) if total_ho_requests > 0 else 0
        
        # Charge serveurs
        ds_loads = [ds.load for ds in self.network.distribution_servers]
        avg_ds_load = np.mean(ds_loads) if ds_loads else 0
        ns_loads = [len(ns.registered_nodes) for ns in self.network.network_servers]
        avg_ns_load = np.mean(ns_loads) if ns_loads else 0
        
        # Mettre à jour l'historique
        self.time_history.append(current_time)
        self.latency_history.append(avg_latency)
        self.pdr_history.append(pdr)
        self.handover_count_history.append(len(all_handovers))
        self.energy_history.append(avg_energy)
        self.throughput_history.append(throughput)
        self.ho_success_history.append(ho_success_rate)
        self.jitter_history.append(jitter)
        
        # Graphique de latence
        if len(self.time_history) > 1:
            self.ax_latency.clear()
            self.ax_latency.plot(list(self.time_history), list(self.latency_history), 
                               'b-', linewidth=2, label='Latency', color='#2E86AB')
            self.ax_latency.set_title('Handover Latency (ms)', fontweight='bold', fontsize=10, pad=15)
            self.ax_latency.set_xlabel('Time (s)', fontsize=9, labelpad=22)
            self.ax_latency.xaxis.set_label_coords(1.0, -0.25)
            self.ax_latency.set_ylabel('Latency (ms)', fontsize=9, labelpad=5)
            self.ax_latency.grid(True, alpha=0.3)
            self.ax_latency.legend(fontsize=8)
            # Ajuster automatiquement les limites x pour afficher toutes les données
            if len(self.time_history) > 0:
                max_time = max(self.time_history)
                # S'assurer que l'axe X s'étend jusqu'à la durée complète de la simulation
                self.ax_latency.set_xlim(left=0, right=max(self.duration, max_time * 1.05))
                self.ax_latency.relim()
                self.ax_latency.autoscale_view()
        
        # Graphique PDR
        if len(self.time_history) > 1:
            self.ax_pdr.clear()
            self.ax_pdr.plot(list(self.time_history), list(self.pdr_history),
                           'g-', linewidth=2, label='PDR')
            self.ax_pdr.set_title('PDR (%)', fontweight='bold', fontsize=10, pad=15)
            self.ax_pdr.set_xlabel('Time (s)', fontsize=9, labelpad=22)
            self.ax_pdr.xaxis.set_label_coords(1.0, -0.25)
            self.ax_pdr.set_ylabel('PDR (%)', fontsize=9, labelpad=5)
            self.ax_pdr.set_ylim(0, 100)
            self.ax_pdr.grid(True, alpha=0.3)
            self.ax_pdr.legend(fontsize=8)
            # Ajuster automatiquement les limites x pour afficher toutes les données
            if len(self.time_history) > 0:
                max_time = max(self.time_history)
                self.ax_pdr.set_xlim(left=0, right=max(self.duration, max_time * 1.05))
                self.ax_pdr.relim()
                self.ax_pdr.autoscale_view()
        
        # Graphique Consommation Énergétique (Nouveau)
        if len(self.time_history) > 1:
            self.ax_energy.clear()
            self.ax_energy.plot(list(self.time_history), list(self.energy_history),
                              'm-', linewidth=2, label='Energy', color='#9C27B0')
            self.ax_energy.set_title('Energy (mJ/node)', fontweight='bold', fontsize=10, pad=25)
            self.ax_energy.set_xlabel('Time (s)', fontsize=9, labelpad=22)
            self.ax_energy.xaxis.set_label_coords(1.0, -0.25)
            self.ax_energy.set_ylabel('Energy (mJ)', fontsize=9, labelpad=5)
            self.ax_energy.grid(True, alpha=0.3)
            self.ax_energy.legend(fontsize=8)
            # Ajuster automatiquement les limites x pour afficher toutes les données
            if len(self.time_history) > 0:
                max_time = max(self.time_history)
                self.ax_energy.set_xlim(left=0, right=max(self.duration, max_time * 1.05))
                self.ax_energy.relim()
                self.ax_energy.autoscale_view()
        
        # Graphique Throughput (Nouveau)
        if len(self.time_history) > 1:
            self.ax_throughput.clear()
            self.ax_throughput.plot(list(self.time_history), list(self.throughput_history),
                                   'c-', linewidth=2, label='Throughput', color='#00BCD4')
            self.ax_throughput.set_title('Throughput (B/s)', fontweight='bold', fontsize=10, pad=25)
            self.ax_throughput.set_xlabel('Time (s)', fontsize=9, labelpad=22)
            self.ax_throughput.xaxis.set_label_coords(1.0, -0.25)
            self.ax_throughput.set_ylabel('Throughput (B/s)', fontsize=9, labelpad=5)
            self.ax_throughput.grid(True, alpha=0.3)
            self.ax_throughput.legend(fontsize=8)
            # Ajuster automatiquement les limites x pour afficher toutes les données
            if len(self.time_history) > 0:
                max_time = max(self.time_history)
                self.ax_throughput.set_xlim(left=0, right=max(self.duration, max_time * 1.05))
                self.ax_throughput.relim()
                self.ax_throughput.autoscale_view()
        
        # Graphique Taux de Succès Handovers (Nouveau)
        if len(self.time_history) > 1:
            self.ax_ho_success.clear()
            self.ax_ho_success.plot(list(self.time_history), list(self.ho_success_history),
                                    '-', linewidth=2, label='Success', color='#CC5500')
            self.ax_ho_success.set_title('HO Success (%)', fontweight='bold', fontsize=10, pad=25)
            self.ax_ho_success.set_xlabel('Time (s)', fontsize=9, labelpad=22)
            self.ax_ho_success.xaxis.set_label_coords(1.0, -0.25)
            self.ax_ho_success.set_ylabel('Success (%)', fontsize=9, labelpad=5)
            self.ax_ho_success.set_ylim(0, 100)
            self.ax_ho_success.grid(True, alpha=0.3)
            self.ax_ho_success.legend(fontsize=8)
            # Ajuster automatiquement les limites x pour afficher toutes les données
            if len(self.time_history) > 0:
                max_time = max(self.time_history)
                self.ax_ho_success.set_xlim(left=0, right=max(self.duration, max_time * 1.05))
                self.ax_ho_success.relim()
                self.ax_ho_success.autoscale_view()
        
        # Graphique Jitter (Nouveau)
        if len(self.time_history) > 1:
            self.ax_jitter.clear()
            self.ax_jitter.plot(list(self.time_history), list(self.jitter_history),
                               'r-', linewidth=2, label='Jitter', color='#F44336')
            self.ax_jitter.set_title('Jitter (ms)', fontweight='bold', fontsize=10, pad=25)
            self.ax_jitter.set_xlabel('Time (s)', fontsize=9, labelpad=22)
            self.ax_jitter.xaxis.set_label_coords(1.0, -0.25)
            self.ax_jitter.set_ylabel('Jitter (ms)', fontsize=9, labelpad=5)
            self.ax_jitter.grid(True, alpha=0.3)
            self.ax_jitter.legend(fontsize=8)
            # Ajuster automatiquement les limites x pour afficher toutes les données
            if len(self.time_history) > 0:
                max_time = max(self.time_history)
                self.ax_jitter.set_xlim(left=0, right=max(self.duration, max_time * 1.05))
                self.ax_jitter.relim()
                self.ax_jitter.autoscale_view()
        
        # Statistiques textuelles
        # Calculer les statistiques de mobilité
        nodes_moving = sum(1 for v in node_velocities if v > 0.1)
        avg_velocity = np.mean(node_velocities) if node_velocities else 0
        max_velocity = max(node_velocities) if node_velocities else 0
        
        # Compter les changements de zone récents
        zone_changes = sum(1 for ed in self.network.end_devices 
                          if ed.device_id in self.node_trajectories 
                          and len(self.node_trajectories[ed.device_id]) > 1
                          and self.node_trajectories[ed.device_id][-1][0] != self.node_trajectories[ed.device_id][-2][0])
        
        # Calculer distance totale
        total_distance = sum(ed.total_distance_traveled for ed in self.network.end_devices)
        total_zone_changes = sum(ed.zone_changes for ed in self.network.end_devices)
        
        # Taux d'erreur
        total_errors = sum(ed.transmission_errors for ed in self.network.end_devices)
        error_rate = (total_errors / total_sent * 100) if total_sent > 0 else 0
        
        # Format avec séparateur plus large
        stats_str = f"""
REAL-TIME STATISTICS
{'='*60}
Time: {current_time:.1f}s | Nodes: {len(self.network.end_devices)}
Packets: {total_sent} sent, {self.network.app_server_packets_received} received
PDR: {pdr:.2f}% | Errors: {error_rate:.2f}%

HANDOVER:
  Total: {len(all_handovers)} | Intra-DS: {len([h for h in all_handovers if h.handover_type.value == 'intra_DS'])}
  Inter-DS: {len([h for h in all_handovers if h.handover_type.value == 'inter_DS'])}
  Latency: {avg_latency:.2f}ms | Jitter: {jitter:.2f}ms
  Success: {ho_success_rate:.1f}%

ENERGY & PERFORMANCE:
  Energy: {avg_energy:.2f} mJ/node | Total: {total_energy:.2f} mJ
  Throughput: {throughput:.1f} B/s
  Efficiency: {(self.network.app_server_packets_received/total_energy) if total_energy > 0 else 0:.2f} pkt/mJ

MOBILITY:
  In motion: {nodes_moving}/{len(self.network.end_devices)}
  Speed: {avg_velocity:.2f} m/s (max: {max_velocity:.2f})
  Distance: {total_distance:.1f}m | Zone changes: {total_zone_changes}

SERVER LOAD:
  DS: {avg_ds_load:.1f} (max: {max(ds_loads) if ds_loads else 0:.1f})
  NS: {avg_ns_load:.1f} (max: {max(ns_loads) if ns_loads else 0:.1f})
        """
        
        self.ax_stats.clear()
        self.ax_stats.axis('off')
        
        # Fond blanc avec bordure bleue fine (comme dans l'image)
        self.ax_stats.add_patch(Rectangle((0, 0), 1, 1, transform=self.ax_stats.transAxes,
                                         facecolor='white', alpha=1.0,
                                         edgecolor='#2196F3', linewidth=1.5,
                                         zorder=0))
        
        # Titre principal dans une boîte bleue avec fond blanc (comme dans l'image)
        self.ax_stats.text(0.5, 0.96, 'REAL-TIME STATISTICS', 
                          fontsize=8.5, fontweight='bold', color='#1976D2',
                          ha='center', va='top', transform=self.ax_stats.transAxes,
                          bbox=dict(boxstyle='round,pad=0.4', facecolor='white', 
                                  alpha=1.0, edgecolor='#1976D2', linewidth=1.5))
        
        # Ligne de séparation verticale entre les deux sections
        self.ax_stats.plot([0.5, 0.5], [0.15, 0.92], color='#E0E0E0', 
                          linewidth=1, transform=self.ax_stats.transAxes, zorder=1)
        
        y_pos = 0.88
        line_height = 0.055
        
        # ===== SECTION GAUCHE : GÉNÉRAL =====
        # Titre avec icône carrée bleue
        self.ax_stats.add_patch(Rectangle((0.03, y_pos-0.015), 0.015, 0.015, 
                                         transform=self.ax_stats.transAxes,
                                         facecolor='#1976D2', edgecolor='#1976D2', zorder=2))
        self.ax_stats.text(0.06, y_pos, 'GENERAL', fontsize=8, fontweight='bold',
                          color='#1976D2', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos -= line_height * 1.3
        
        # Contenu section Général
        self.ax_stats.text(0.05, y_pos, f'Time: {current_time:.1f}s', fontsize=7.5,
                          color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos -= line_height
        self.ax_stats.text(0.05, y_pos, f'Nodes: {len(self.network.end_devices)}', fontsize=7.5,
                          color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos -= line_height
        self.ax_stats.text(0.05, y_pos, f'Packets: {total_sent} → {self.network.app_server_packets_received}', 
                          fontsize=7.5, color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos -= line_height
        # PDR en vert (comme dans l'image)
        self.ax_stats.text(0.05, y_pos, f'PDR: {pdr:.2f}%', fontsize=7.5,
                          color='#2E7D32', fontweight='bold',
                          transform=self.ax_stats.transAxes, ha='left', va='top')
        
        # ===== SECTION DROITE : HANDOVER =====
        y_pos = 0.88
        # Titre avec icône carrée violette
        self.ax_stats.add_patch(Rectangle((0.53, y_pos-0.015), 0.015, 0.015, 
                                         transform=self.ax_stats.transAxes,
                                         facecolor='#7B1FA2', edgecolor='#7B1FA2', zorder=2))
        self.ax_stats.text(0.56, y_pos, 'HANDOVER', fontsize=8, fontweight='bold',
                          color='#7B1FA2', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos -= line_height * 1.3
        
        # Contenu section Handover
        intra_ds = len([h for h in all_handovers if h.handover_type.value == 'intra_DS'])
        inter_ds = len([h for h in all_handovers if h.handover_type.value == 'inter_DS'])
        self.ax_stats.text(0.53, y_pos, f'Total: {len(all_handovers)}', fontsize=7.5,
                          color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos -= line_height
        self.ax_stats.text(0.53, y_pos, f'Intra-DS: {intra_ds} | Inter-DS: {inter_ds}', 
                          fontsize=7.5, color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos -= line_height
        # Latence en bleu (comme dans l'image)
        self.ax_stats.text(0.53, y_pos, f'Latency: {avg_latency:.2f}ms', fontsize=7.5,
                          color='#1976D2', fontweight='bold',
                          transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos -= line_height
        self.ax_stats.text(0.53, y_pos, f'Jitter: {jitter:.2f}ms', fontsize=7.5,
                          color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos -= line_height
        # Succès en vert (comme dans l'image)
        self.ax_stats.text(0.53, y_pos, f'Success: {ho_success_rate:.1f}%', fontsize=7.5,
                          color='#2E7D32', fontweight='bold',
                          transform=self.ax_stats.transAxes, ha='left', va='top')
        
        # ===== SECTION GAUCHE : ÉNERGIE & PERFORMANCE =====
        y_pos_left = y_pos - line_height * 1.5
        # Titre avec icône carrée violette
        self.ax_stats.add_patch(Rectangle((0.03, y_pos_left-0.015), 0.015, 0.015, 
                                         transform=self.ax_stats.transAxes,
                                         facecolor='#9C27B0', edgecolor='#9C27B0', zorder=2))
        self.ax_stats.text(0.06, y_pos_left, 'ENERGY & PERFORMANCE', fontsize=8, fontweight='bold',
                          color='#9C27B0', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos_left -= line_height * 1.3
        
        # Contenu section Énergie
        efficiency = (self.network.app_server_packets_received/total_energy) if total_energy > 0 else 0
        self.ax_stats.text(0.05, y_pos_left, f'Energy: {avg_energy:.2f} mJ/node', fontsize=7.5,
                          color='#9C27B0', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos_left -= line_height
        self.ax_stats.text(0.05, y_pos_left, f'Total: {total_energy:.2f} mJ', fontsize=7.5,
                          color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos_left -= line_height
        self.ax_stats.text(0.05, y_pos_left, f'Throughput: {throughput:.1f} B/s', fontsize=7.5,
                          color='#00BCD4', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos_left -= line_height
        self.ax_stats.text(0.05, y_pos_left, f'Efficiency: {efficiency:.2f} pkt/mJ', fontsize=7.5,
                          color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        
        # ===== SECTION DROITE : MOBILITÉ =====
        y_pos_right = y_pos - line_height * 1.5
        # Titre avec icône carrée orange
        self.ax_stats.add_patch(Rectangle((0.53, y_pos_right-0.015), 0.015, 0.015, 
                                         transform=self.ax_stats.transAxes,
                                         facecolor='#FF9800', edgecolor='#FF9800', zorder=2))
        self.ax_stats.text(0.56, y_pos_right, 'MOBILITY', fontsize=8, fontweight='bold',
                          color='#FF9800', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos_right -= line_height * 1.3
        
        # Contenu section Mobilité
        self.ax_stats.text(0.53, y_pos_right, f'In motion: {nodes_moving}/{len(self.network.end_devices)}', 
                          fontsize=7.5, color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos_right -= line_height
        self.ax_stats.text(0.53, y_pos_right, f'Speed: {avg_velocity:.2f} m/s', fontsize=7.5,
                          color='#FF9800', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos_right -= line_height
        self.ax_stats.text(0.53, y_pos_right, f'Max: {max_velocity:.2f} m/s', fontsize=7.5,
                          color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos_right -= line_height
        # Distance totale parcourue par tous les nœuds
        self.ax_stats.text(0.53, y_pos_right, f'Distance: {total_distance:.1f}m', fontsize=7.5,
                          color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        self.ax_stats.text(0.53, y_pos_right-0.01, '  (totale parcourue)', fontsize=6.5, 
                          color='#757575', style='italic', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos_right -= line_height * 1.4
        self.ax_stats.text(0.53, y_pos_right, f'Zone changes: {total_zone_changes}', fontsize=7.5,
                          color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        
        # ===== SECTION GAUCHE : CHARGE SERVEURS =====
        y_pos_left = y_pos_left - line_height * 1.2
        # Titre avec icône carrée rouge
        self.ax_stats.add_patch(Rectangle((0.03, y_pos_left-0.015), 0.015, 0.015, 
                                         transform=self.ax_stats.transAxes,
                                         facecolor='#D32F2F', edgecolor='#D32F2F', zorder=2))
        self.ax_stats.text(0.06, y_pos_left, 'SERVER LOAD', fontsize=8, fontweight='bold',
                          color='#D32F2F', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos_left -= line_height * 1.3
        
        # Contenu section Charge avec explications
        max_ds = max(ds_loads) if ds_loads else 0
        max_ns = max(ns_loads) if ns_loads else 0
        # DS: nombre de nœuds gérés (dans la table de mobilité)
        self.ax_stats.text(0.05, y_pos_left, f'DS: {avg_ds_load:.1f} (max: {max_ds:.1f})', 
                          fontsize=7.5, color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        self.ax_stats.text(0.05, y_pos_left-0.01, '  (managed nodes)', fontsize=6.5, 
                          color='#757575', style='italic', transform=self.ax_stats.transAxes, ha='left', va='top')
        y_pos_left -= line_height * 1.4
        # NS: nombre de nœuds enregistrés
        self.ax_stats.text(0.05, y_pos_left, f'NS: {avg_ns_load:.1f} (max: {max_ns:.1f})', 
                          fontsize=7.5, color='#424242', transform=self.ax_stats.transAxes, ha='left', va='top')
        self.ax_stats.text(0.05, y_pos_left-0.01, '  (registered nodes)', fontsize=6.5, 
                          color='#757575', style='italic', transform=self.ax_stats.transAxes, ha='left', va='top')
        
        # Graphique handovers par zone
        handovers_zone1 = sum(1 for h in all_handovers if h.source_ds == 1)
        handovers_zone2 = sum(1 for h in all_handovers if h.source_ds == 2)
        handovers_inter = sum(1 for h in all_handovers if h.handover_type.value == 'inter_DS')
        
        self.ax_handovers.clear()
        ho_values = [handovers_zone1, handovers_zone2, handovers_inter]
        bars = self.ax_handovers.bar(['Zone 1', 'Zone 2', 'Inter-DS'],
                                    ho_values,
                                    color=['#64B5F6', '#EF5350', '#7B1FA2'], alpha=0.7)
        # Échelle Y dynamique pour que les barres soient proportionnelles
        max_ho = max(ho_values) if ho_values else 1
        self.ax_handovers.set_ylim(0, max(5, max_ho) * 1.15 + 0.5)
        self.ax_handovers.set_title('Handovers by Zone', fontweight='bold', fontsize=10, pad=25)
        self.ax_handovers.set_ylabel('Nombre', fontsize=9, labelpad=5)
        self.ax_handovers.grid(True, alpha=0.3, axis='y')
        
        # Ajouter les valeurs sur les barres
        for bar in bars:
            height = bar.get_height()
            y_pos = height + (max_ho * 0.03) if height > 0 else 0.1
            self.ax_handovers.text(bar.get_x() + bar.get_width()/2., y_pos,
                                  f'{int(height)}', ha='center', va='bottom', fontsize=8)
        
        # Graphique Charge Serveurs (Nouveau)
        self.ax_load.clear()
        load_values = [ds_loads[0] if len(ds_loads) > 0 else 0,
                       ds_loads[1] if len(ds_loads) > 1 else 0,
                       ns_loads[0] if len(ns_loads) > 0 else 0,
                       ns_loads[1] if len(ns_loads) > 1 else 0,
                       ns_loads[2] if len(ns_loads) > 2 else 0]
        load_bars = self.ax_load.bar(['DS1', 'DS2', 'NS1', 'NS2', 'NS3'],
                                    load_values,
                                    color=['#5C6BC0', '#C62828', '#42A5F5', '#42A5F5', '#E57373'],
                                    alpha=0.7)
        # Échelle Y dynamique pour que les barres soient proportionnelles aux valeurs
        max_load = max(load_values) if load_values else 1
        self.ax_load.set_ylim(0, max(5, max_load) * 1.15 + 0.5)
        self.ax_load.set_title('Server Load', fontweight='bold', fontsize=10, pad=25)
        self.ax_load.set_ylabel('Charge (nœuds)', fontsize=9, labelpad=5)
        self.ax_load.set_xticklabels(['DS1', 'DS2', 'NS1', 'NS2', 'NS3'], rotation=45, ha='right', fontsize=8)
        self.ax_load.grid(True, alpha=0.3, axis='y')
        
        # Ajouter les valeurs sur les barres
        for bar in load_bars:
            height = bar.get_height()
            if height > 0:
                y_pos = height + (max_load * 0.03)
                self.ax_load.text(bar.get_x() + bar.get_width()/2., y_pos,
                                 f'{int(height)}', ha='center', va='bottom', fontsize=8)
        
        return []
    
    def run_animation(self, duration: float = 600.0):
        """Lance l'animation en temps réel"""
        self.duration = duration
        print("Démarrage de la visualisation en temps réel...")
        print(f"Durée: {duration} secondes")
        print("La simulation s'arrêtera automatiquement à la fin de la durée.\n")
        
        # Démarrer les processus de simulation
        for ed in self.network.end_devices:
            self.network.env.process(ed.move())
            self.network.env.process(ed.transmit(self.network))
        
        # Lancer l'animation avec la simulation intégrée pour les deux figures
        # Calculer le nombre de frames nécessaire (avec un peu de marge)
        frames = int(duration / self.update_interval) + 10
        
        # Créer une fonction wrapper pour mettre à jour les deux figures
        def update_both(f):
            result = self.update(f)
            # Forcer la mise à jour immédiate des deux figures en temps réel
            try:
                # Utiliser draw_idle() pour performance puis flush_events() pour temps réel
                self.fig_topology.canvas.draw_idle()
                self.fig_metrics.canvas.draw_idle()
                # Forcer le traitement des événements pour mise à jour immédiate
                self.fig_topology.canvas.flush_events()
                self.fig_metrics.canvas.flush_events()
            except:
                pass
            return result
        
        # Utiliser une seule animation qui met à jour les deux figures
        # L'animation est attachée à la première figure mais met à jour les deux
        ani = animation.FuncAnimation(self.fig_topology, update_both, frames=frames,
                                      interval=int(self.update_interval * 1000),
                                      blit=False, cache_frame_data=False,
                                      repeat=False)
        self.animation = ani  # Stocker une référence pour pouvoir l'arrêter
        
        try:
            # Afficher les deux figures - matplotlib gère automatiquement plusieurs figures
            plt.show(block=True)
        except KeyboardInterrupt:
            print("\n[INFO] Visualisation interrompue par l'utilisateur")
        except Exception as e:
            print(f"\n[ATTENTION] Erreur visualisation: {e}")
        
        # S'assurer que la simulation est complète même si la fenêtre est fermée
        if not self.simulation_complete and self.network.env.now < duration:
            remaining = duration - self.network.env.now
            print(f"\n[INFO] Finalisation de la simulation ({remaining:.1f}s restantes)...")
            self.network.env.run(until=duration)
            self.simulation_complete = True
        
        # Vérification finale
        if self.network.env.now < duration:
            print(f"\n[INFO] Simulation complétée jusqu'à {self.network.env.now:.1f}s (objectif: {duration}s)")
            self.network.env.run(until=duration)
        
        print(f"\n[OK] Simulation terminée à {self.network.env.now:.1f}s")
        plt.close('all')
        return self.animation


def run_realtime_simulation(num_nodes: int = 10, duration: float = 600.0):
    """Lance une simulation avec visualisation en temps réel"""
    
    print("="*70)
    print("SIMULATION GMPD - VISUALISATION EN TEMPS RÉEL")
    print("="*70)
    print(f"\nConfiguration:")
    print(f"  - Nombre de nœuds: {num_nodes}")
    print(f"  - Durée: {duration} secondes")
    print(f"  - Zone de simulation: 1000m x 1000m")
    print()
    
    # Créer l'environnement de simulation
    env = simpy.Environment()
    
    # Créer le réseau
    network = GMPDNetwork(env, num_nodes=num_nodes)
    
    # Créer la visualisation
    viz = RealTimeVisualization(network, update_interval=0.5)
    
    # Lancer l'animation
    viz.run_animation(duration=duration)


if __name__ == '__main__':
    import sys
    
    num_nodes = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    duration = float(sys.argv[2]) if len(sys.argv) > 2 else 600.0
    
    run_realtime_simulation(num_nodes=num_nodes, duration=duration)
