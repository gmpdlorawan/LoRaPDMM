"""
Simulation GMPD - Gestion de Mobilité Partiellement Distribuée pour LoRaWAN
Version Python avec SimPy
"""

import simpy
import numpy as np
import random
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
from enum import Enum
import time


class HandoverType(Enum):
    """Types de handover"""
    INTRA_DS = "intra_DS"
    INTER_DS = "inter_DS"


class MobilityModel(Enum):
    """Modèles de mobilité des End Devices"""
    RANDOM_WAYPOINT = "random_waypoint"
    GAUSS_MARKOV = "gauss_markov"


@dataclass
class NodePosition:
    """Position d'un nœud"""
    x: float
    y: float
    zone_id: int


# Constantes LoRaWAN (EU868) — latence totale = T_sim + T_ToA + T_prop
T_TOA_MS = 56.0           # Time-on-Air (SF7, charge utile 20 octets), en ms
T_PROP_MS = 20.0          # Propagation, en ms
T_TOA_S = T_TOA_MS / 1000.0

DUTY_CYCLE = 0.01         # Cycle de service 1 % (EU868)
DUTY_CYCLE_WINDOW_S = 3600.0
MAX_AIRTIME_S = DUTY_CYCLE * DUTY_CYCLE_WINDOW_S  # 36 s / heure

RECEIVE_DELAY1_S = 1.0    # RX1 : 1 s après la fin de l'uplink
RECEIVE_DELAY2_S = 2.0    # RX2 : 2 s après la fin de l'uplink (1 s + 1 s)

CS_MAX_CONCURRENT = 5     # Capacité de coordination simultanée du CS
CS_LOAD_DELAY_FACTOR = 0.015  # Délai supplémentaire par requête en file (s)
CS_NETWORK_LOAD_FACTOR = 0.003  # Délai supplémentaire par tranche de 10 nœuds (s)

# Transfert de contexte (sensibilité à la taille)
CONTEXT_SIZE_MINIMAL_BYTES = 128   # Clés de session minimales
CONTEXT_SIZE_STANDARD_BYTES = 256  # État LoRaWAN 1.0.x typique
CONTEXT_SIZE_FULL_BYTES = 512      # Contexte complet (files downlink, compteurs…)
CONTEXT_TRANSFER_PER_BYTE_MS = 0.08  # 0,08 ms/octet (~41 ms pour 512 o)

# Collisions / interférences radio (ALOHA pur par cellule NS)
INTERFERENCE_BASE_PROB = 0.005     # Erreurs hors collision
INTERFERENCE_PER_CONCURRENT = 0.04 # Dégradation par émetteur concurrent
LORA_CAPTURE_BASE_PROB = 0.45      # Effet capture LoRa si 1 seul concurrent

# Passerelle LoRaWAN (duty cycle downlink EU868)
GW_DUTY_CYCLE = 0.01
GW_MAX_DOWNLINK_AIRTIME_S = GW_DUTY_CYCLE * DUTY_CYCLE_WINDOW_S
GW_DOWNLINK_TOA_S = T_TOA_S

# Aire de simulation et mobilité Gauss-Markov
AREA_WIDTH = 1500.0
AREA_HEIGHT = 1500.0
MOBILITY_UPDATE_INTERVAL = 0.1  # Pas de mise à jour position (s)
GM_ALPHA = 0.85           # Coefficient de mémoire (0 = Brownien, 1 = ligne droite)
GM_SPEED_STD = 0.5        # Écart-type vitesse (m/s)
GM_ANGLE_STD = np.pi / 4  # Écart-type direction (rad)


def parse_mobility_model(value) -> MobilityModel:
    """Convertit une chaîne ou enum en MobilityModel."""
    if isinstance(value, MobilityModel):
        return value
    key = str(value).lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "rwp": MobilityModel.RANDOM_WAYPOINT,
        "random_waypoint": MobilityModel.RANDOM_WAYPOINT,
        "gm": MobilityModel.GAUSS_MARKOV,
        "gauss_markov": MobilityModel.GAUSS_MARKOV,
        "gaussmarkov": MobilityModel.GAUSS_MARKOV,
    }
    if key not in aliases:
        raise ValueError(
            f"Modèle de mobilité inconnu: {value!r}. "
            f"Utiliser: random_waypoint, gauss_markov"
        )
    return aliases[key]


def finalize_handover_latency(metrics: 'HandoverMetrics') -> None:
    """Calcule la latence radio et totale à partir de la latence simulée."""
    metrics.latency_radio_ms = T_TOA_MS + T_PROP_MS
    metrics.latency_total_ms = (
        metrics.latency_sim_ms + metrics.latency_rx_wait_ms + metrics.latency_radio_ms
    )
    metrics.latency = metrics.latency_sim_ms


def compute_context_transfer_delay_s(context_size_bytes: int, inter_ds: bool = False) -> float:
    """Délai de transfert de contexte proportionnel à la taille (octets)."""
    if inter_ds:
        base = random.uniform(0.04, 0.12)
    else:
        base = random.uniform(0.01, 0.05)
    size_delay = context_size_bytes * CONTEXT_TRANSFER_PER_BYTE_MS / 1000.0
    return base + size_delay


@dataclass
class HandoverMetrics:
    """Métriques de handover"""
    node_id: int
    handover_type: HandoverType
    detection_time: float
    establishment_time: float
    latency: float
    source_ns: int
    target_ns: int
    source_ds: int
    target_ds: int
    latency_sim_ms: float = 0.0
    latency_rx_wait_ms: float = 0.0
    latency_radio_ms: float = 0.0
    latency_total_ms: float = 0.0
    context_transfer_ms: float = 0.0


class CellRadioChannel:
    """Canal radio partagé par cellule NS — collisions ALOHA et interférences."""

    def __init__(self, env: simpy.Environment, cell_id: int):
        self.env = env
        self.cell_id = cell_id
        self.active_transmissions: List[Tuple[float, int]] = []
        self.collision_count = 0
        self.interference_count = 0
        self.successful_uplinks = 0

    def _prune(self) -> None:
        now = self.env.now
        self.active_transmissions = [(end, nid) for end, nid in self.active_transmissions if end > now]

    def attempt_uplink(self, node_id: int) -> Tuple[bool, str]:
        self._prune()
        concurrent = len(self.active_transmissions)
        end_time = self.env.now + T_TOA_S
        self.active_transmissions.append((end_time, node_id))

        if concurrent > 0:
            capture_prob = max(0.05, LORA_CAPTURE_BASE_PROB - 0.12 * concurrent)
            if random.random() < capture_prob:
                self.successful_uplinks += 1
                return True, 'capture'
            self.collision_count += 1
            return False, 'collision'

        interference_prob = min(
            0.45,
            INTERFERENCE_BASE_PROB + INTERFERENCE_PER_CONCURRENT * concurrent,
        )
        if random.random() < interference_prob:
            self.interference_count += 1
            return False, 'interference'

        self.successful_uplinks += 1
        return True, 'ok'


class Gateway:
    """Passerelle LoRaWAN — duty cycle downlink EU868."""

    def __init__(self, env: simpy.Environment, gw_id: int, zone_id: int,
                 x: float, y: float, coverage_radius: float = 800.0):
        self.env = env
        self.gw_id = gw_id
        self.zone_id = zone_id
        self.x = x
        self.y = y
        self.coverage_radius = coverage_radius
        self.downlink_airtime_log: List[Tuple[float, float]] = []
        self.duty_cycle_blocks = 0
        self.downlinks_sent = 0

    def _prune_downlink_log(self) -> None:
        cutoff = self.env.now - DUTY_CYCLE_WINDOW_S
        self.downlink_airtime_log = [(t, d) for t, d in self.downlink_airtime_log if t > cutoff]

    def _current_downlink_airtime(self) -> float:
        self._prune_downlink_log()
        return sum(d for _, d in self.downlink_airtime_log)

    def wait_for_downlink_duty_cycle(self, airtime_needed: float = GW_DOWNLINK_TOA_S):
        while self._current_downlink_airtime() + airtime_needed > GW_MAX_DOWNLINK_AIRTIME_S:
            if not self.downlink_airtime_log:
                self.duty_cycle_blocks += 1
                yield self.env.timeout(1.0)
                continue
            oldest_t = min(t for t, _ in self.downlink_airtime_log)
            wait = oldest_t + DUTY_CYCLE_WINDOW_S - self.env.now + 0.001
            if wait > 0:
                self.duty_cycle_blocks += 1
                yield self.env.timeout(wait)
            else:
                self._prune_downlink_log()

    def record_downlink(self) -> None:
        self.downlink_airtime_log.append((self.env.now, GW_DOWNLINK_TOA_S))
        self.downlinks_sent += 1

    def covers(self, x: float, y: float) -> bool:
        return np.sqrt((x - self.x) ** 2 + (y - self.y) ** 2) <= self.coverage_radius


class EndDevice:
    """End Device (Nœud IoT mobile)"""
    
    def __init__(self, env: simpy.Environment, device_id: int, initial_x: float, 
                 initial_y: float, speed: float, transmission_interval: float = 10.0,
                 mobility_model: MobilityModel = MobilityModel.RANDOM_WAYPOINT,
                 gm_alpha: float = GM_ALPHA,
                 area_width: float = AREA_WIDTH,
                 area_height: float = AREA_HEIGHT):
        self.env = env
        self.device_id = device_id
        self.area_width = area_width
        self.area_height = area_height
        self.zone_boundary_x = area_width / 2.0
        self.position = NodePosition(initial_x, initial_y, self._get_zone(initial_x))
        self.speed = speed
        self.mean_speed = speed
        self.transmission_interval = transmission_interval
        self.mobility_model = parse_mobility_model(mobility_model)
        self.gm_alpha = gm_alpha
        self.current_ns = None
        self.current_ds = None
        self.packets_sent = 0
        self.packets_received = 0
        
        # Métriques supplémentaires
        self.energy_consumed = 0.0  # Consommation énergétique (mJ)
        self.total_distance_traveled = 0.0  # Distance totale parcourue (m)
        self.zone_changes = 0  # Nombre de changements de zone
        self.last_position = (initial_x, initial_y)  # Position précédente
        self.transmission_errors = 0  # Erreurs de transmission
        self.handovers_successful = 0  # Handovers réussis
        self.handovers_failed = 0  # Handovers échoués
        
        # Contraintes LoRaWAN
        self.airtime_log: List[Tuple[float, float]] = []  # (timestamp, durée ToA)
        self.last_uplink_end_time: Optional[float] = None
        self.duty_cycle_blocks = 0
        self.collision_losses = 0
        self.interference_losses = 0
        
        # Random Waypoint
        self.target_x = random.uniform(0, self.area_width)
        self.target_y = random.uniform(0, self.area_height)
        
        # Gauss-Markov : vitesse et angle courants
        self.gm_speed = self.mean_speed
        self.gm_angle = random.uniform(0, 2 * np.pi)
        
    def _get_zone(self, x: float) -> int:
        """Détermine la zone selon la position X."""
        return 1 if x < self.zone_boundary_x else 2

    def _apply_displacement(self, step_dx: float, step_dy: float, step_time: float):
        """Applique un déplacement, met à jour métriques et détecte les changements de zone."""
        self.position.x += step_dx
        self.position.y += step_dy
        
        distance_step = np.sqrt(step_dx ** 2 + step_dy ** 2)
        self.total_distance_traveled += distance_step
        self.energy_consumed += distance_step * 0.1
        
        old_zone = self.position.zone_id
        self.position.zone_id = self._get_zone(self.position.x)
        
        if old_zone != self.position.zone_id:
            self.zone_changes += 1
            yield self.env.process(self._trigger_handover(old_zone, self.position.zone_id))
        
        self.last_position = (self.position.x, self.position.y)
        yield self.env.timeout(step_time)
    
    def move(self):
        """Simule le mouvement selon le modèle configuré."""
        if self.mobility_model == MobilityModel.GAUSS_MARKOV:
            yield from self._move_gauss_markov()
        else:
            yield from self._move_random_waypoint()

    def _move_random_waypoint(self):
        """Random Waypoint : déplacement vers des destinations aléatoires avec pauses."""
        while True:
            dx = self.target_x - self.position.x
            dy = self.target_y - self.position.y
            distance = np.sqrt(dx ** 2 + dy ** 2)
            
            if distance < 10:
                self.target_x = random.uniform(0, self.area_width)
                self.target_y = random.uniform(0, self.area_height)
                yield self.env.timeout(random.uniform(1, 5))
            else:
                move_time = distance / self.speed
                steps = max(1, int(move_time / MOBILITY_UPDATE_INTERVAL))
                step_dx = dx / steps
                step_dy = dy / steps
                step_time = move_time / steps
                
                for _ in range(steps):
                    yield from self._apply_displacement(step_dx, step_dy, step_time)

    def _move_gauss_markov(self):
        """Gauss-Markov : trajectoires corrélées (piétons, véhicules urbains)."""
        alpha = self.gm_alpha
        one_minus_alpha2 = np.sqrt(max(0.0, 1.0 - alpha ** 2))
        
        while True:
            self.gm_speed = (
                alpha * self.gm_speed
                + (1.0 - alpha) * self.mean_speed
                + GM_SPEED_STD * one_minus_alpha2 * random.gauss(0.0, 1.0)
            )
            self.gm_speed = float(np.clip(self.gm_speed, 0.5, 8.0))
            
            self.gm_angle += GM_ANGLE_STD * one_minus_alpha2 * random.gauss(0.0, 1.0)
            self.gm_angle = float(self.gm_angle % (2.0 * np.pi))
            
            dt = MOBILITY_UPDATE_INTERVAL
            step_dx = self.gm_speed * np.cos(self.gm_angle) * dt
            step_dy = self.gm_speed * np.sin(self.gm_angle) * dt
            
            new_x = self.position.x + step_dx
            new_y = self.position.y + step_dy
            
            if new_x < 0.0 or new_x >= self.area_width:
                self.gm_angle = np.pi - self.gm_angle
                new_x = float(np.clip(new_x, 0.0, self.area_width - 1e-3))
                step_dx = new_x - self.position.x
            if new_y < 0.0 or new_y >= self.area_height:
                self.gm_angle = -self.gm_angle
                new_y = float(np.clip(new_y, 0.0, self.area_height - 1e-3))
                step_dy = new_y - self.position.y
            
            yield from self._apply_displacement(step_dx, step_dy, dt)
    
    def _trigger_handover(self, old_zone: int, new_zone: int):
        """Déclenche un handover lors d'un changement de zone"""
        # Simuler la détection de handover
        yield self.env.timeout(0.001)  # Délai de détection minimal

    def _prune_airtime_log(self) -> None:
        """Retire les entrées d'airtime hors de la fenêtre glissante (1 h)."""
        cutoff = self.env.now - DUTY_CYCLE_WINDOW_S
        self.airtime_log = [(t, d) for t, d in self.airtime_log if t > cutoff]

    def _current_airtime(self) -> float:
        self._prune_airtime_log()
        return sum(d for _, d in self.airtime_log)

    def wait_for_duty_cycle(self, airtime_needed: float = T_TOA_S):
        """Attend jusqu'à ce que le cycle de service 1 % autorise la transmission."""
        while self._current_airtime() + airtime_needed > MAX_AIRTIME_S:
            if not self.airtime_log:
                self.duty_cycle_blocks += 1
                yield self.env.timeout(1.0)
                continue
            oldest_t = min(t for t, _ in self.airtime_log)
            wait = oldest_t + DUTY_CYCLE_WINDOW_S - self.env.now + 0.001
            if wait > 0:
                self.duty_cycle_blocks += 1
                yield self.env.timeout(wait)
            else:
                self._prune_airtime_log()

    def record_uplink(self) -> None:
        """Enregistre une transmission uplink (ToA + fin de trame)."""
        self.airtime_log.append((self.env.now, T_TOA_S))
        self.last_uplink_end_time = self.env.now + T_TOA_S

    def time_until_rx_window(self, use_rx2: bool = False) -> float:
        """Temps (s) avant l'ouverture de RX1 ou RX2 après le dernier uplink."""
        delay = RECEIVE_DELAY2_S if use_rx2 else RECEIVE_DELAY1_S
        if self.last_uplink_end_time is None:
            return 0.0
        return max(0.0, self.last_uplink_end_time + delay - self.env.now)
    
    def transmit(self, network):
        """Transmet des paquets périodiquement (décalage aléatoire anti-synchronisation)."""
        yield self.env.timeout(random.uniform(0, self.transmission_interval))
        while True:
            interval_jitter = self.transmission_interval * random.uniform(0.92, 1.08)
            yield self.env.timeout(interval_jitter)
            yield self.env.process(self.wait_for_duty_cycle())
            
            self.packets_sent += 1
            tx_energy = 0.025 * T_TOA_S
            self.energy_consumed += tx_energy
            self.record_uplink()
            
            cell_id = network.get_cell_id_for_device(self.device_id)
            ok, cause = network.cell_channels[cell_id].attempt_uplink(self.device_id)
            if not ok:
                self.transmission_errors += 1
                if cause == 'collision':
                    self.collision_losses += 1
                else:
                    self.interference_losses += 1
                continue
            
            yield self.env.process(network.handle_packet(self.device_id, self.position))


class NetworkServer:
    """Network Server (NS)"""
    
    def __init__(self, env: simpy.Environment, ns_id: int, zone_id: int, ds_id: int):
        self.env = env
        self.ns_id = ns_id
        self.zone_id = zone_id
        self.ds_id = ds_id
        self.registered_nodes = set()
        self.packets_received = 0
        self.packets_forwarded = 0
        self.processing_time_total = 0.0  # Temps total de traitement
        self.processing_operations = 0  # Nombre d'opérations
        
    def register_node(self, node_id: int):
        """Enregistre un nœud"""
        self.registered_nodes.add(node_id)
    
    def unregister_node(self, node_id: int):
        """Désenregistre un nœud (après handover vers un autre NS)"""
        self.registered_nodes.discard(node_id)
    
    def handle_packet(self, node_id: int):
        """Traite un paquet (fonction génératrice pour SimPy)"""
        start_time = self.env.now
        self.packets_received += 1
        
        # Simuler le temps de traitement
        processing_time = random.uniform(0.001, 0.005)  # 1-5 ms
        yield self.env.timeout(processing_time)
        self.processing_time_total += processing_time
        self.processing_operations += 1
        
        if node_id in self.registered_nodes:
            self.packets_forwarded += 1
            return True
        return False


class DistributionServer:
    """Distribution Server (DS) - Gère les handovers intra-zone"""
    
    def __init__(self, env: simpy.Environment, ds_id: int, zone_id: int, 
                 network_servers: List[NetworkServer], central_server,
                 end_devices: Optional[List['EndDevice']] = None,
                 gateways: Optional[List[Gateway]] = None,
                 context_size_bytes: int = CONTEXT_SIZE_STANDARD_BYTES,
                 baseline_centralized: bool = False):
        self.env = env
        self.ds_id = ds_id
        self.zone_id = zone_id
        self.network_servers = {ns.ns_id: ns for ns in network_servers if ns.zone_id == zone_id}
        self.central_server = central_server
        self.end_devices = end_devices or []
        self.gateways = gateways or []
        self.context_size_bytes = context_size_bytes
        self.baseline_centralized = baseline_centralized  # LoRaWAN+DS-C : tout passe par le central
        self.mobility_table = {}  # node_id -> ns_id
        self.handover_metrics = []
        self.handover_requests = 0  # Nombre total de requêtes
        self.handover_successes = 0  # Handovers réussis
        self.handover_failures = 0  # Handovers échoués
        self.load = 0  # Charge du serveur (nombre de nœuds gérés)

    def _get_end_device(self, node_id: int) -> Optional['EndDevice']:
        if 0 <= node_id < len(self.end_devices):
            return self.end_devices[node_id]
        return None

    def _get_gateway(self, node_id: int) -> Optional[Gateway]:
        ed = self._get_end_device(node_id)
        if ed is None:
            return None
        for gw in self.gateways:
            if gw.zone_id == self.zone_id and gw.covers(ed.position.x, ed.position.y):
                return gw
        for gw in self.gateways:
            if gw.zone_id == self.zone_id:
                return gw
        return None

    def _wait_for_downlink_rx_window(self, node_id: int, use_rx2: bool = False) -> float:
        """Attend RX1/RX2 puis le duty cycle downlink passerelle."""
        start = self.env.now
        ed = self._get_end_device(node_id)
        if ed is None:
            return 0.0
        wait_s = ed.time_until_rx_window(use_rx2=use_rx2)
        if wait_s > 0:
            yield self.env.timeout(wait_s)
        gw = self._get_gateway(node_id)
        if gw is not None:
            yield self.env.process(gw.wait_for_downlink_duty_cycle())
            gw.record_downlink()
        return (self.env.now - start) * 1000.0
        
    def handle_handover_request(self, node_id: int, source_ns: int, target_ns: int):
        """Algorithme 1: Handover Intra-DS (ou via CS si baseline_centralized)"""
        self.handover_requests += 1
        detection_time = self.env.now
        
        # Vérifier si c'est un handover intra-DS
        source_ns_obj = self.network_servers.get(source_ns)
        target_ns_obj = self.network_servers.get(target_ns)
        
        # LoRaWAN+DS-C : même en intra-DS, on passe par le CS (latence centralisée)
        if self.baseline_centralized and source_ns_obj and target_ns_obj:
            try:
                yield self.env.process(
                    self.central_server.handle_inter_ds_handover(
                        node_id, self.ds_id, self.ds_id, source_ns, target_ns
                    )
                )
                candidate_ns = self._select_best_ns(node_id, target_ns)
                yield self.env.process(self._transfer_context(node_id, source_ns, candidate_ns))
                rx_wait_ms = yield self.env.process(
                    self._wait_for_downlink_rx_window(node_id, use_rx2=False)
                )
                self.mobility_table[node_id] = candidate_ns
                self.load = len(self.mobility_table)
                self.handover_successes += 1
            except Exception:
                self.handover_failures += 1
                raise
            return
        
        if source_ns_obj and target_ns_obj:
            try:
                # Handover intra-DS : phases détection (1-5 ms) et décision (2-10 ms)
                yield self.env.timeout(random.uniform(0.001, 0.005))
                yield self.env.timeout(random.uniform(0.002, 0.01))
                # Sélectionner le NS optimal
                candidate_ns = self._select_best_ns(node_id, target_ns)
                ctx_ms = yield self.env.process(self._transfer_context(node_id, source_ns, candidate_ns))
                server_end = self.env.now
                rx_wait_ms = yield self.env.process(
                    self._wait_for_downlink_rx_window(node_id, use_rx2=False)
                )
                self.mobility_table[node_id] = candidate_ns
                self.load = len(self.mobility_table)
                
                establishment_time = self.env.now
                latency_sim_ms = (server_end - detection_time) * 1000

                metrics = HandoverMetrics(
                    node_id=node_id,
                    handover_type=HandoverType.INTRA_DS,
                    detection_time=detection_time,
                    establishment_time=establishment_time,
                    latency=latency_sim_ms,
                    source_ns=source_ns,
                    target_ns=candidate_ns,
                    source_ds=self.ds_id,
                    target_ds=self.ds_id,
                    latency_sim_ms=latency_sim_ms,
                    latency_rx_wait_ms=rx_wait_ms,
                    context_transfer_ms=ctx_ms,
                )
                finalize_handover_latency(metrics)

                self.handover_metrics.append(metrics)
                self.handover_successes += 1
            except Exception:
                self.handover_failures += 1
                raise
        else:
            # Handover inter-DS - déléguer au CS
            metrics = yield self.env.process(
                self.central_server.handle_inter_ds_handover(
                    node_id, self.ds_id, None, source_ns, target_ns
                )
            )
        
        return metrics
    
    def _select_best_ns(self, node_id: int, preferred_ns: int) -> int:
        """Sélectionne le meilleur NS basé sur RSSI, SNR, charge"""
        # Simplification: retourner le NS préféré
        # Dans une implémentation complète, on évaluerait RSSI, SNR, charge
        return preferred_ns
    
    def _transfer_context(self, node_id: int, source_ns: int, target_ns: int):
        """Transfère le contexte de session — délai proportionnel à context_size_bytes."""
        transfer_delay = compute_context_transfer_delay_s(self.context_size_bytes, inter_ds=False)
        yield self.env.timeout(transfer_delay)
        
        if source_ns in self.network_servers:
            self.network_servers[source_ns].unregister_node(node_id)
        if target_ns in self.network_servers:
            self.network_servers[target_ns].register_node(node_id)
        return transfer_delay * 1000.0


class CentralServer:
    """Central Server (CS) - Coordonne les handovers inter-zone"""
    
    def __init__(self, env: simpy.Environment, end_devices: Optional[List['EndDevice']] = None,
                 gateways: Optional[List[Gateway]] = None,
                 context_size_bytes: int = CONTEXT_SIZE_STANDARD_BYTES,
                 num_nodes: int = 10,
                 max_concurrent: int = CS_MAX_CONCURRENT):
        self.env = env
        self.end_devices = end_devices or []
        self.gateways = gateways or []
        self.context_size_bytes = context_size_bytes
        self.num_nodes = num_nodes
        self.global_mobility_table = {}  # node_id -> (ds_id, ns_id)
        self.handover_metrics = []
        self.inter_ds_requests = 0  # Requêtes inter-DS
        self.inter_ds_successes = 0  # Succès inter-DS
        self.inter_ds_failures = 0  # Échecs inter-DS
        self.coordination_time_total = 0.0  # Temps total de coordination
        self.coordination_resource = simpy.Resource(env, capacity=max_concurrent)
        self.queue_wait_times: List[float] = []
        self.max_queue_depth = 0
        self.load_delay_total = 0.0

    def _get_end_device(self, node_id: int) -> Optional['EndDevice']:
        if 0 <= node_id < len(self.end_devices):
            return self.end_devices[node_id]
        return None

    def _current_load_factor(self) -> int:
        """Nombre de requêtes en attente ou en cours de traitement."""
        return len(self.coordination_resource.queue) + len(self.coordination_resource.users)

    def _get_gateway(self, node_id: int, target_ds: int) -> Optional[Gateway]:
        ed = self._get_end_device(node_id)
        if ed is None:
            return None
        for gw in self.gateways:
            if gw.zone_id == target_ds and gw.covers(ed.position.x, ed.position.y):
                return gw
        for gw in self.gateways:
            if gw.zone_id == target_ds:
                return gw
        return None

    def _wait_for_downlink_rx_window(self, node_id: int, target_ds: int, use_rx2: bool = True) -> float:
        start = self.env.now
        ed = self._get_end_device(node_id)
        if ed is None:
            return 0.0
        wait_s = ed.time_until_rx_window(use_rx2=use_rx2)
        if wait_s > 0:
            yield self.env.timeout(wait_s)
        gw = self._get_gateway(node_id, target_ds)
        if gw is not None:
            yield self.env.process(gw.wait_for_downlink_duty_cycle())
            gw.record_downlink()
        return (self.env.now - start) * 1000.0
    
    def handle_inter_ds_handover(self, node_id: int, source_ds: int, target_ds: int,
                                  source_ns: int, target_ns: int) -> HandoverMetrics:
        """Algorithme 2: Handover Inter-DS"""
        self.inter_ds_requests += 1
        detection_time = self.env.now

        queue_start = self.env.now
        req = self.coordination_resource.request()
        yield req
        queue_wait = self.env.now - queue_start
        self.queue_wait_times.append(queue_wait)
        queue_depth = self._current_load_factor()
        self.max_queue_depth = max(self.max_queue_depth, queue_depth)
        
        try:
            # Phase détection (1-5 ms) et décision (2-10 ms)
            yield self.env.timeout(random.uniform(0.001, 0.005))
            yield self.env.timeout(random.uniform(0.002, 0.01))
            
            # Vérifier la table globale de mobilité
            if node_id in self.global_mobility_table:
                old_ds, old_ns = self.global_mobility_table[node_id]
                if source_ds is None:
                    source_ds = old_ds
                if source_ns is None:
                    source_ns = old_ns
            
            # Coordonner le transfert de contexte (migration inter-DS)
            coord_start = self.env.now
            load_factor = self._current_load_factor()
            ctx_ms = yield self.env.process(
                self._coordinate_context_transfer(
                    node_id, source_ds, target_ds, source_ns, target_ns, load_factor=load_factor
                )
            )
            coord_time = self.env.now - coord_start
            self.coordination_time_total += coord_time
            
            server_end = self.env.now
            rx_wait_ms = yield self.env.process(
                self._wait_for_downlink_rx_window(node_id, target_ds, use_rx2=True)
            )
            
            self.global_mobility_table[node_id] = (target_ds, target_ns)
            
            establishment_time = self.env.now
            latency_sim_ms = (server_end - detection_time) * 1000
            
            metrics = HandoverMetrics(
                node_id=node_id,
                handover_type=HandoverType.INTER_DS,
                detection_time=detection_time,
                establishment_time=establishment_time,
                latency=latency_sim_ms,
                source_ns=source_ns,
                target_ns=target_ns,
                source_ds=source_ds,
                target_ds=target_ds,
                latency_sim_ms=latency_sim_ms,
                latency_rx_wait_ms=rx_wait_ms,
                context_transfer_ms=ctx_ms,
            )
            finalize_handover_latency(metrics)
            
            self.handover_metrics.append(metrics)
            self.inter_ds_successes += 1
            return metrics
        except Exception:
            self.inter_ds_failures += 1
            raise
        finally:
            self.coordination_resource.release(req)
    
    def _coordinate_context_transfer(self, node_id: int, source_ds: int, target_ds: int,
                                      source_ns: int, target_ns: int, load_factor: int = 1):
        """Coordonne le transfert de contexte entre zones."""
        network_load = self.num_nodes // 10
        transfer_delay = compute_context_transfer_delay_s(self.context_size_bytes, inter_ds=True)
        load_penalty = load_factor * CS_LOAD_DELAY_FACTOR
        network_penalty = network_load * CS_NETWORK_LOAD_FACTOR
        self.load_delay_total += load_penalty + network_penalty
        coordination_delay = (
            transfer_delay * (1.0 + 0.08 * load_factor + 0.05 * network_load)
            + load_penalty + network_penalty
        )
        yield self.env.timeout(coordination_delay)
        return coordination_delay * 1000.0


class GMPDNetwork:
    """Réseau GMPD complet (ou LoRaWAN+DS-C si baseline_centralized=True).

    Par défaut, la topologie est:
      - 2 NS en zone 1, 1 NS en zone 2
      - 1 DS par zone
    On peut personnaliser le nombre de NS par zone via ns_per_zone.
    """
    
    def __init__(self, env: simpy.Environment, num_nodes: int = 10, 
                 num_gateways: int = 3, num_zones: int = 2,
                 baseline_centralized: bool = False,
                 ns_per_zone=None,
                 mobility_model: MobilityModel = MobilityModel.RANDOM_WAYPOINT,
                 gm_alpha: float = GM_ALPHA,
                 area_width: float = AREA_WIDTH,
                 area_height: float = AREA_HEIGHT,
                 context_size_bytes: int = CONTEXT_SIZE_STANDARD_BYTES,
                 cs_max_concurrent: Optional[int] = None):
        self.env = env
        self.num_nodes = num_nodes
        self.num_gateways = num_gateways
        self.num_zones = num_zones
        self.baseline_centralized = baseline_centralized
        self.mobility_model = parse_mobility_model(mobility_model)
        self.gm_alpha = gm_alpha
        self.area_width = area_width
        self.area_height = area_height
        self.context_size_bytes = context_size_bytes
        
        if cs_max_concurrent is None:
            cs_max_concurrent = max(2, min(CS_MAX_CONCURRENT, 6 - num_nodes // 20))
        self.cs_max_concurrent = cs_max_concurrent
        
        self.central_server = CentralServer(
            env,
            context_size_bytes=context_size_bytes,
            num_nodes=num_nodes,
            max_concurrent=cs_max_concurrent,
        )
        
        # Nombre de NS par zone (par défaut: [2, 1] pour 2 zones)
        if ns_per_zone is None:
            if self.num_zones == 2:
                ns_per_zone = [2, 1]
            else:
                ns_per_zone = [1] * self.num_zones
        # Normaliser la taille de la liste
        if len(ns_per_zone) < self.num_zones:
            ns_per_zone = list(ns_per_zone) + [1] * (self.num_zones - len(ns_per_zone))
        elif len(ns_per_zone) > self.num_zones:
            ns_per_zone = list(ns_per_zone[:self.num_zones])
        self.ns_per_zone = [max(1, int(x)) for x in ns_per_zone]
        
        # Network Servers dynamiques par zone
        self.network_servers = []
        self.zone_ns_ids = {}  # zone_id -> [ns_id...]
        ns_id = 1
        for zone_id in range(1, self.num_zones + 1):
            ids = []
            for _ in range(self.ns_per_zone[zone_id - 1]):
                # Un seul DS par zone (id = zone)
                ns = NetworkServer(env, ns_id, zone_id, zone_id)
                self.network_servers.append(ns)
                ids.append(ns_id)
                ns_id += 1
            self.zone_ns_ids[zone_id] = ids
        
        self.cell_channels: Dict[int, CellRadioChannel] = {}
        for ns in self.network_servers:
            self.cell_channels[ns.ns_id] = CellRadioChannel(env, ns.ns_id)
        
        self.gateways: List[Gateway] = []
        for gw_idx in range(num_gateways):
            zone_id = (gw_idx % num_zones) + 1
            half = area_width / 2.0
            if zone_id == 1:
                gx = half * 0.5 if gw_idx % 2 == 0 else half * 0.85
            else:
                gx = half + half * 0.5 if gw_idx % 2 == 0 else half + half * 0.85
            gy = area_height * (0.3 + 0.4 * (gw_idx % 3) / 2.0)
            self.gateways.append(Gateway(env, gw_idx + 1, zone_id, gx, gy))
        
        # End Devices
        self.end_devices = []
        for i in range(num_nodes):
            x = random.uniform(0, area_width)
            y = random.uniform(0, area_height)
            speed = random.uniform(1.0, 5.0)  # 1-5 m/s
            ed = EndDevice(
                env, i, x, y, speed,
                mobility_model=self.mobility_model,
                gm_alpha=gm_alpha,
                area_width=area_width,
                area_height=area_height,
            )
            self.end_devices.append(ed)
        
        self.central_server.end_devices = self.end_devices
        self.central_server.gateways = self.gateways
        
        # Distribution Servers
        self.distribution_servers = []
        for zone_id in range(1, self.num_zones + 1):
            zone_ns_objs = [ns for ns in self.network_servers if ns.zone_id == zone_id]
            ds = DistributionServer(
                env,
                zone_id,
                zone_id,
                zone_ns_objs,
                self.central_server,
                end_devices=self.end_devices,
                gateways=self.gateways,
                context_size_bytes=context_size_bytes,
                baseline_centralized=baseline_centralized,
            )
            self.distribution_servers.append(ds)
        
        # Initialiser les associations ED -> NS
        for i, ed in enumerate(self.end_devices):
            zone = ed.position.zone_id
            zone_ids = self.zone_ns_ids.get(zone, [])
            if not zone_ids:
                zone_ids = [ns.ns_id for ns in self.network_servers]
            ed.current_ns = random.choice(zone_ids)
            ed.current_ds = zone
            
            for ns in self.network_servers:
                if ns.ns_id == ed.current_ns:
                    ns.register_node(i)
                    break
        
        # Application Server
        self.app_server_packets_received = 0
        self.app_server_packets_expected = 0

    def resolve_target_ns(self, node_id: int, position: NodePosition) -> int:
        """Détermine le NS cible selon la position du nœud."""
        ed = self.end_devices[node_id]
        zone = position.zone_id
        zone_ids = self.zone_ns_ids.get(zone, [])
        if not zone_ids:
            return ed.current_ns
        k = len(zone_ids)
        half_width = ed.area_width / 2.0
        width = half_width / k if k > 0 else half_width
        if zone == 1:
            local_x = max(0.0, min(half_width - 0.1, position.x))
        else:
            local_x = max(0.0, min(half_width - 0.1, position.x - half_width))
        idx = min(int(local_x / width), k - 1)
        return zone_ids[idx]

    def get_cell_id_for_device(self, node_id: int) -> int:
        """Identifiant de cellule radio (NS) pour collisions/interférences."""
        ed = self.end_devices[node_id]
        return self.resolve_target_ns(node_id, ed.position)
        
    def handle_packet(self, node_id: int, position: NodePosition):
        """Gère un paquet reçu d'un End Device"""
        ed = self.end_devices[node_id]
        target_ns = self.resolve_target_ns(node_id, position)
        
        # Vérifier si un handover est nécessaire
        if ed.current_ns != target_ns:
            source_ns = ed.current_ns
            ed.current_ns = target_ns
            zone = position.zone_id
            target_ds = zone
            
            # Déclencher le handover
            try:
                if ed.current_ds == target_ds:
                    # Handover intra-DS
                    ds = self.distribution_servers[target_ds - 1]
                    yield self.env.process(
                        ds.handle_handover_request(node_id, source_ns, target_ns)
                    )
                    ed.handovers_successful += 1
                else:
                    # Handover inter-DS (coordination par le CS)
                    source_ds = ed.current_ds
                    ed.current_ds = target_ds
                    yield self.env.process(
                        self.central_server.handle_inter_ds_handover(
                            node_id, source_ds, target_ds, source_ns, target_ns
                        )
                    )
                    # Mettre à jour les NS : désenregistrer du source, enregistrer dans le cible
                    self.network_servers[source_ns - 1].unregister_node(node_id)
                    self.network_servers[target_ns - 1].register_node(node_id)
                    ed.handovers_successful += 1
            except Exception:
                ed.handovers_failed += 1
        
        # Traiter le paquet
        ns = next((n for n in self.network_servers if n.ns_id == target_ns), None)
        if ns is None:
            return
        result = yield self.env.process(ns.handle_packet(node_id))
        if result:
            self.app_server_packets_received += 1
        
        self.app_server_packets_expected += 1
    
    def run_simulation(self, duration: float = 600.0):
        """Lance la simulation"""
        # Démarrer les processus de mobilité
        for ed in self.end_devices:
            self.env.process(ed.move())
            self.env.process(ed.transmit(self))
        
        # Exécuter la simulation
        self.env.run(until=duration)
    
    def get_topology_state(self) -> Dict:
        """État actuel de la topologie pour affichage en temps réel (positions, associations, charges)."""
        nodes = []
        for ed in self.end_devices:
            nodes.append({
                'id': ed.device_id,
                'x': ed.position.x,
                'y': ed.position.y,
                'zone': ed.position.zone_id,
                'ns': ed.current_ns,
                'ds': ed.current_ds,
            })
        ns_loads = [len(ns.registered_nodes) for ns in self.network_servers]
        ds_loads = [ds.load for ds in self.distribution_servers]
        return {
            'nodes': nodes,
            'ns_loads': ns_loads,
            'ds_loads': ds_loads,
            'sim_time': self.env.now,
        }
    
    def get_metrics(self) -> Dict:
        """Récupère les métriques de simulation"""
        # Latence de handover
        all_handovers = []
        for ds in self.distribution_servers:
            all_handovers.extend(ds.handover_metrics)
        all_handovers.extend(self.central_server.handover_metrics)
        
        latencies = [h.latency_sim_ms for h in all_handovers] if all_handovers else [0]
        latencies_total = [h.latency_total_ms for h in all_handovers] if all_handovers else [0]
        latencies_rx = [h.latency_rx_wait_ms for h in all_handovers] if all_handovers else [0]
        avg_latency = np.mean(latencies) if latencies else 0
        avg_latency_total = np.mean(latencies_total) if latencies_total else 0
        avg_rx_wait = np.mean(latencies_rx) if latencies_rx else 0
        min_latency = np.min(latencies_total) if latencies_total else 0
        max_latency = np.max(latencies_total) if latencies_total else 0
        std_latency = np.std(latencies_total) if len(latencies_total) > 1 else 0
        
        # Jitter (variation de latence)
        jitter = std_latency if latencies else 0
        
        # PDR
        total_sent = sum(ed.packets_sent for ed in self.end_devices)
        total_errors = sum(ed.transmission_errors for ed in self.end_devices)
        pdr = (self.app_server_packets_received / total_sent * 100) if total_sent > 0 else 0
        error_rate = (total_errors / total_sent * 100) if total_sent > 0 else 0
        
        # Handovers par type
        intra_ds_handovers = [h for h in all_handovers if h.handover_type == HandoverType.INTRA_DS]
        inter_ds_handovers = [h for h in all_handovers if h.handover_type == HandoverType.INTER_DS]
        
        # Taux de succès des handovers
        total_ho_requests = sum(ds.handover_requests for ds in self.distribution_servers) + \
                           self.central_server.inter_ds_requests
        total_ho_successes = sum(ds.handover_successes for ds in self.distribution_servers) + \
                            self.central_server.inter_ds_successes
        ho_success_rate = (total_ho_successes / total_ho_requests * 100) if total_ho_requests > 0 else 0
        
        # Consommation énergétique
        total_energy = sum(ed.energy_consumed for ed in self.end_devices)
        avg_energy_per_node = total_energy / len(self.end_devices) if self.end_devices else 0
        
        # Distance parcourue
        total_distance = sum(ed.total_distance_traveled for ed in self.end_devices)
        avg_distance_per_node = total_distance / len(self.end_devices) if self.end_devices else 0
        
        # Changements de zone
        total_zone_changes = sum(ed.zone_changes for ed in self.end_devices)
        
        # Vitesse moyenne des nœuds (m/s)
        avg_speed_m_s = np.mean([ed.speed for ed in self.end_devices]) if self.end_devices else 0
        
        # Throughput (débit)
        simulation_time = self.env.now
        throughput = (self.app_server_packets_received * 20) / simulation_time if simulation_time > 0 else 0  # bytes/s
        
        # Charge des serveurs
        ds_loads = [ds.load for ds in self.distribution_servers]
        avg_ds_load = np.mean(ds_loads) if ds_loads else 0
        max_ds_load = np.max(ds_loads) if ds_loads else 0
        
        ns_loads = [len(ns.registered_nodes) for ns in self.network_servers]
        avg_ns_load = np.mean(ns_loads) if ns_loads else 0
        max_ns_load = np.max(ns_loads) if ns_loads else 0
        
        # Temps de traitement NS
        avg_processing_time = np.mean([ns.processing_time_total / ns.processing_operations 
                                      for ns in self.network_servers 
                                      if ns.processing_operations > 0]) if any(ns.processing_operations > 0 for ns in self.network_servers) else 0
        
        # Temps de coordination CS
        avg_coordination_time = (self.central_server.coordination_time_total / 
                                self.central_server.inter_ds_requests * 1000) if self.central_server.inter_ds_requests > 0 else 0
        
        cs_queue_waits = self.central_server.queue_wait_times
        avg_cs_queue_wait_ms = np.mean(cs_queue_waits) * 1000 if cs_queue_waits else 0
        max_cs_queue_wait_ms = max(cs_queue_waits) * 1000 if cs_queue_waits else 0
        
        total_duty_cycle_blocks = sum(ed.duty_cycle_blocks for ed in self.end_devices)
        total_collisions = sum(ch.collision_count for ch in self.cell_channels.values())
        total_interference = sum(ch.interference_count for ch in self.cell_channels.values())
        collision_rate = (total_collisions / total_sent * 100) if total_sent > 0 else 0
        
        gw_duty_blocks = sum(gw.duty_cycle_blocks for gw in self.gateways)
        ctx_transfers = [h.context_transfer_ms for h in all_handovers if h.context_transfer_ms > 0]
        avg_context_transfer_ms = np.mean(ctx_transfers) if ctx_transfers else 0
        
        return {
            'num_nodes': self.num_nodes,
            'simulation_time_s': simulation_time,
            'mobility_model': self.mobility_model.value,
            'gm_alpha': self.gm_alpha if self.mobility_model == MobilityModel.GAUSS_MARKOV else None,
            'context_size_bytes': self.context_size_bytes,
            'cs_max_concurrent': self.cs_max_concurrent,
            
            # Métriques de handover
            'avg_handover_latency_ms': avg_latency,
            'avg_handover_latency_total_ms': avg_latency_total,
            'avg_handover_latency_sim_ms': avg_latency,
            'avg_handover_latency_radio_ms': T_TOA_MS + T_PROP_MS,
            'avg_rx_wait_ms': avg_rx_wait,
            'min_handover_latency_ms': min_latency,
            'max_handover_latency_ms': max_latency,
            'std_handover_latency_ms': std_latency,
            'jitter_ms': jitter,
            'total_handovers': len(all_handovers),
            'intra_ds_handovers': len(intra_ds_handovers),
            'inter_ds_handovers': len(inter_ds_handovers),
            'handover_success_rate_percent': ho_success_rate,
            'avg_context_transfer_ms': avg_context_transfer_ms,
            
            # Métriques de paquets
            'packets_sent': total_sent,
            'packets_received': self.app_server_packets_received,
            'packets_lost': total_sent - self.app_server_packets_received,
            'pdr_percent': pdr,
            'error_rate_percent': error_rate,
            'total_collisions': total_collisions,
            'total_interference_losses': total_interference,
            'collision_rate_percent': collision_rate,
            'throughput_bytes_per_sec': throughput,
            
            # Métriques énergétiques
            'total_energy_consumed_mj': total_energy,
            'avg_energy_per_node_mj': avg_energy_per_node,
            'energy_efficiency_packets_per_mj': (self.app_server_packets_received / total_energy) if total_energy > 0 else 0,
            
            # Métriques de mobilité
            'total_distance_traveled_m': total_distance,
            'avg_distance_per_node_m': avg_distance_per_node,
            'total_zone_changes': total_zone_changes,
            'avg_zone_changes_per_node': total_zone_changes / len(self.end_devices) if self.end_devices else 0,
            'avg_speed_m_s': avg_speed_m_s,
            'nodes_in_motion': len(self.end_devices),
            
            # Métriques de charge serveurs
            'avg_ds_load': avg_ds_load,
            'max_ds_load': max_ds_load,
            'avg_ns_load': avg_ns_load,
            'max_ns_load': max_ns_load,
            'avg_processing_time_ms': avg_processing_time * 1000,
            'avg_coordination_time_ms': avg_coordination_time,
            'avg_cs_queue_wait_ms': avg_cs_queue_wait_ms,
            'max_cs_queue_wait_ms': max_cs_queue_wait_ms,
            'max_cs_queue_depth': self.central_server.max_queue_depth,
            'cs_load_delay_total_s': self.central_server.load_delay_total,
            
            # Contraintes LoRaWAN
            'duty_cycle_percent': DUTY_CYCLE * 100,
            'total_duty_cycle_blocks': total_duty_cycle_blocks,
            'avg_duty_cycle_blocks_per_node': total_duty_cycle_blocks / len(self.end_devices) if self.end_devices else 0,
            'gw_duty_cycle_blocks': gw_duty_blocks,
            'gw_downlinks_sent': sum(gw.downlinks_sent for gw in self.gateways),
            
            # Détails
            'handover_details': all_handovers
        }
